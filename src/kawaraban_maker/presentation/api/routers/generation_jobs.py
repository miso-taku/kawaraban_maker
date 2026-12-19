"""生成ジョブのエンドポイント.

ルートは async def にして、イベントループ上でユースケースを呼ぶ。新規生成の開始は
同期のユースケースを await を挟まずに呼ぶことで、二重起動の確認と保存・起動の間に
他のリクエストが割り込まないようにする（design.md）。
"""

from uuid import UUID

from fastapi import APIRouter, Request

from kawaraban_maker.application.dto.generation_requests import NewWorkRequest
from kawaraban_maker.presentation.api.schemas.generation_job_schemas import (
    ActiveJobResponse,
    CreateGenerationJobRequest,
    JobAcceptedResponse,
    JobResponse,
)
from kawaraban_maker.presentation.api.services import GenerationServices

router = APIRouter(prefix="/api/generation-jobs", tags=["generation-jobs"])


def _services(request: Request) -> GenerationServices:
    services: GenerationServices = request.app.state.services
    return services


@router.post("", status_code=202)
async def create_generation_job(
    body: CreateGenerationJobRequest, request: Request
) -> JobAcceptedResponse:
    """新規生成を開始する（202）. 進捗は GET で確認する."""
    view = _services(request).start_new_work.execute(
        NewWorkRequest(body.event, body.publisher, body.medium)
    )
    return JobAcceptedResponse(job_id=view.job_id, status=view.status)


@router.get("/active")
async def get_active_generation_job(request: Request) -> ActiveJobResponse:
    """進行中のジョブ（画面の再読み込み時の復帰用）. なければ job は null."""
    view = _services(request).get_active_job.execute()
    return ActiveJobResponse(job=JobResponse.of(view) if view is not None else None)


@router.get("/{job_id}")
async def get_generation_job(job_id: UUID, request: Request) -> JobResponse:
    """ジョブの状態を返す."""
    return JobResponse.of(_services(request).get_job.execute(job_id))
