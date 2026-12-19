"""ユースケースの出力（画面・APIに渡す表示内容）."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob


@dataclass(frozen=True)
class FailureView:
    step: str | None
    message: str
    retryable: bool


@dataclass(frozen=True)
class JobResultView:
    work_id: UUID
    version_number: int


@dataclass(frozen=True)
class JobView:
    """生成ジョブの状態（functional-design.md 8.3節）."""

    job_id: UUID
    kind: str
    status: str
    current_step: str | None
    completed_steps: tuple[str, ...]
    revision_count: int
    max_revisions: int
    failure: FailureView | None
    result: JobResultView | None
    started_at: datetime | None
    finished_at: datetime | None

    @classmethod
    def of(
        cls, job: GenerationJob, max_revisions: int, version_number: int | None = None
    ) -> "JobView":
        """ジョブを表示内容にする. 完了したジョブは結果のバージョン番号を渡す."""
        failure = job.failure
        result = (
            JobResultView(job.work_id, version_number)
            if job.work_id is not None and version_number is not None
            else None
        )
        return cls(
            job_id=job.id,
            kind=job.kind.value,
            status=job.status.value,
            current_step=job.current_step.value if job.current_step else None,
            completed_steps=tuple(step.value for step in job.completed_steps),
            revision_count=job.revision_count,
            max_revisions=max_revisions,
            failure=(
                FailureView(
                    failure.step.value if failure.step else None,
                    failure.message,
                    failure.retryable,
                )
                if failure is not None
                else None
            ),
            result=result,
            started_at=job.started_at,
            finished_at=job.finished_at,
        )
