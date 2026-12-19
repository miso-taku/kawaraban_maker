"""生成ジョブAPIのリクエスト・レスポンス（functional-design.md 8.2〜8.3節）."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from kawaraban_maker.application.dto.views import JobView


class CreateGenerationJobRequest(BaseModel):
    """新規生成の入力. 文字数などの検証はユースケースが値オブジェクトで行う."""

    event: str
    publisher: str | None = None
    medium: str | None = None


class RegenerationBody(BaseModel):
    """部分再生成の入力. 対象の名前・指示の長さの検証はユースケースが行う."""

    element: str
    instruction: str | None = None


class JobAcceptedResponse(BaseModel):
    job_id: UUID
    status: str


class FailureResponse(BaseModel):
    step: str | None
    message: str
    retryable: bool


class JobResultResponse(BaseModel):
    work_id: UUID
    version_number: int


class JobResponse(BaseModel):
    job_id: UUID
    kind: str
    status: str
    current_step: str | None
    completed_steps: list[str]
    revision_count: int
    max_revisions: int
    failure: FailureResponse | None
    result: JobResultResponse | None
    started_at: datetime | None
    finished_at: datetime | None

    @classmethod
    def of(cls, view: JobView) -> "JobResponse":
        return cls(
            job_id=view.job_id,
            kind=view.kind,
            status=view.status,
            current_step=view.current_step,
            completed_steps=list(view.completed_steps),
            revision_count=view.revision_count,
            max_revisions=view.max_revisions,
            failure=(
                FailureResponse(
                    step=view.failure.step,
                    message=view.failure.message,
                    retryable=view.failure.retryable,
                )
                if view.failure is not None
                else None
            ),
            result=(
                JobResultResponse(
                    work_id=view.result.work_id, version_number=view.result.version_number
                )
                if view.result is not None
                else None
            ),
            started_at=view.started_at,
            finished_at=view.finished_at,
        )


class ActiveJobResponse(BaseModel):
    job: JobResponse | None
