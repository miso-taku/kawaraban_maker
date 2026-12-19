"""SQLiteの生成ジョブリポジトリのテスト."""

from datetime import timedelta
from uuid import uuid4

import pytest

from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobStatus, JobStep
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.sqlite_generation_job_repository import (
    SqliteGenerationJobRepository,
)
from tests.fakes.builders import FIXED_NOW, a_failure_reason, a_running_job, a_usage
from tests.unit.domain.repositories.generation_job_repository_contract import (
    GenerationJobRepositoryContract,
)


class TestSqliteGenerationJobRepositoryContract(GenerationJobRepositoryContract):
    @pytest.fixture
    def repository(self, migrated_database: SqliteDatabase) -> GenerationJobRepository:
        return SqliteGenerationJobRepository(migrated_database)


@pytest.fixture
def repository(migrated_database: SqliteDatabase) -> SqliteGenerationJobRepository:
    return SqliteGenerationJobRepository(migrated_database)


def _assert_same(found: GenerationJob | None, job: GenerationJob) -> None:
    assert found is not None
    attributes = [
        "kind",
        "settings",
        "created_at",
        "work_id",
        "base_version_id",
        "target_elements",
        "status",
        "current_step",
        "completed_steps",
        "revision_count",
        "failure",
        "usages",
        "started_at",
        "finished_at",
        "result_version_id",
    ]
    for name in attributes:
        assert getattr(found, name) == getattr(job, name), name


def test_完了したジョブの作品と結果と完了工程を往復できる(
    repository: SqliteGenerationJobRepository,
) -> None:
    job = a_running_job(JobStep.RESEARCHING)
    job.enter_step(JobStep.REVIEWING)
    job.enter_step(JobStep.SAVING)
    job.succeed(uuid4(), uuid4(), FIXED_NOW + timedelta(minutes=2))

    repository.save(job)

    _assert_same(repository.find_by_id(job.id), job)


def test_失敗したジョブの失敗理由と工程なしの失敗を往復できる(
    repository: SqliteGenerationJobRepository,
) -> None:
    job = a_running_job(JobStep.REVIEWING)
    job.fail(a_failure_reason(JobStep.REVIEWING), FIXED_NOW)

    repository.save(job)

    found = repository.find_by_id(job.id)
    _assert_same(found, job)
    assert found is not None and found.status is JobStatus.FAILED


def test_利用量は記録順に往復し保存し直すと入れ替わる(
    repository: SqliteGenerationJobRepository,
) -> None:
    job = a_running_job(JobStep.WRITING)
    job.record_usage(a_usage(JobStep.WRITING))
    repository.save(job)
    priced = UsageRecord(
        JobStep.ILLUSTRATING, "image-model", image_count=1, estimated_cost_usd=0.04
    )
    job.record_usage(priced)

    repository.save(job)

    found = repository.find_by_id(job.id)
    assert found is not None
    assert found.usages == (a_usage(JobStep.WRITING), priced)


def test_別のインスタンスからも読める(migrated_database: SqliteDatabase) -> None:
    job = a_running_job()
    SqliteGenerationJobRepository(migrated_database).save(job)

    _assert_same(SqliteGenerationJobRepository(migrated_database).find_by_id(job.id), job)
