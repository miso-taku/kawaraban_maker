"""SQLiteによる生成ジョブリポジトリ."""

import sqlite3
from uuid import UUID

from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStatus, JobStep
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from kawaraban_maker.infrastructure.persistence import codecs
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase

_ACTIVE_STATUSES = tuple(status.value for status in JobStatus if status.is_active)

_UPSERT_JOB = """
INSERT INTO generation_jobs (
    id, kind, status, work_id, base_version_id, target_elements, current_step,
    completed_steps, revision_count, failure, settings, result_version_id,
    created_at, started_at, finished_at
) VALUES (
    :id, :kind, :status, :work_id, :base_version_id, :target_elements, :current_step,
    :completed_steps, :revision_count, :failure, :settings, :result_version_id,
    :created_at, :started_at, :finished_at
)
ON CONFLICT (id) DO UPDATE SET
    status = excluded.status,
    work_id = excluded.work_id,
    current_step = excluded.current_step,
    completed_steps = excluded.completed_steps,
    revision_count = excluded.revision_count,
    failure = excluded.failure,
    result_version_id = excluded.result_version_id,
    started_at = excluded.started_at,
    finished_at = excluded.finished_at
"""

_INSERT_USAGE = """
INSERT INTO usage_records (
    job_id, position, step, model_name, input_tokens, output_tokens, image_count,
    estimated_cost_usd
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""


def _optional_uuid(value: str | None) -> UUID | None:
    return None if value is None else UUID(value)


def _optional_str(value: UUID | None) -> str | None:
    return None if value is None else str(value)


def _job_params(job: GenerationJob) -> dict[str, object]:
    return {
        "id": str(job.id),
        "kind": job.kind.value,
        "status": job.status.value,
        "work_id": _optional_str(job.work_id),
        "base_version_id": _optional_str(job.base_version_id),
        "target_elements": codecs.encode_elements(job.target_elements),
        "current_step": None if job.current_step is None else job.current_step.value,
        "completed_steps": codecs.encode_steps(job.completed_steps),
        "revision_count": job.revision_count,
        "failure": codecs.encode_failure(job.failure),
        "settings": codecs.encode_settings(job.settings),
        "result_version_id": _optional_str(job.result_version_id),
        "created_at": codecs.encode_datetime(job.created_at),
        "started_at": codecs.encode_optional_datetime(job.started_at),
        "finished_at": codecs.encode_optional_datetime(job.finished_at),
    }


def _to_usage(row: sqlite3.Row) -> UsageRecord:
    return UsageRecord(
        step=JobStep(row["step"]),
        model_name=row["model_name"],
        input_tokens=row["input_tokens"],
        output_tokens=row["output_tokens"],
        image_count=row["image_count"],
        estimated_cost_usd=row["estimated_cost_usd"],
    )


def _to_job(row: sqlite3.Row, usages: list[UsageRecord]) -> GenerationJob:
    return GenerationJob.reconstruct(
        UUID(row["id"]),
        JobKind(row["kind"]),
        codecs.decode_settings(row["settings"]),
        codecs.decode_datetime(row["created_at"]),
        work_id=_optional_uuid(row["work_id"]),
        base_version_id=_optional_uuid(row["base_version_id"]),
        target_elements=codecs.decode_elements(row["target_elements"]),
        status=JobStatus(row["status"]),
        current_step=None if row["current_step"] is None else JobStep(row["current_step"]),
        completed_steps=codecs.decode_steps(row["completed_steps"]),
        revision_count=row["revision_count"],
        failure=codecs.decode_failure(row["failure"]),
        usages=usages,
        started_at=codecs.decode_optional_datetime(row["started_at"]),
        finished_at=codecs.decode_optional_datetime(row["finished_at"]),
        result_version_id=_optional_uuid(row["result_version_id"]),
    )


class SqliteGenerationJobRepository(GenerationJobRepository):
    """生成ジョブ集約を generation_jobs・usage_records に保存する."""

    def __init__(self, database: SqliteDatabase) -> None:
        self._database = database

    def find_by_id(self, job_id: UUID) -> GenerationJob | None:
        with self._database.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM generation_jobs WHERE id = ?", (str(job_id),)
            ).fetchall()
            return self._load(conn, rows)[0] if rows else None

    def find_active(self) -> list[GenerationJob]:
        placeholders = ", ".join("?" for _ in _ACTIVE_STATUSES)
        with self._database.transaction() as conn:
            rows = conn.execute(
                f"SELECT * FROM generation_jobs WHERE status IN ({placeholders}) "
                "ORDER BY created_at, id",
                _ACTIVE_STATUSES,
            ).fetchall()
            return self._load(conn, rows)

    def save(self, job: GenerationJob) -> None:
        job_id = str(job.id)
        with self._database.transaction(write=True) as conn:
            conn.execute(_UPSERT_JOB, _job_params(job))
            conn.execute("DELETE FROM usage_records WHERE job_id = ?", (job_id,))
            conn.executemany(
                _INSERT_USAGE,
                [
                    (
                        job_id,
                        position,
                        usage.step.value,
                        usage.model_name,
                        usage.input_tokens,
                        usage.output_tokens,
                        usage.image_count,
                        usage.estimated_cost_usd,
                    )
                    for position, usage in enumerate(job.usages)
                ],
            )

    @staticmethod
    def _load(conn: sqlite3.Connection, rows: list[sqlite3.Row]) -> list[GenerationJob]:
        jobs = []
        for row in rows:
            usage_rows = conn.execute(
                "SELECT * FROM usage_records WHERE job_id = ? ORDER BY position", (row["id"],)
            ).fetchall()
            jobs.append(_to_job(row, [_to_usage(usage) for usage in usage_rows]))
        return jobs
