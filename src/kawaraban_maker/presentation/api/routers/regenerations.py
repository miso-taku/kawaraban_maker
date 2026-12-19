"""部分再生成のエンドポイント（functional-design.md 8.6節）.

新規生成と同じく、ルートは async def にして、ユースケースを await を挟まずに呼ぶ
（二重起動の確認と保存・起動の間に他のリクエストが割り込まないようにする）。
"""

from uuid import UUID

from fastapi import APIRouter, Request

from kawaraban_maker.application.dto.generation_requests import RegenerationRequest
from kawaraban_maker.presentation.api.schemas.generation_job_schemas import (
    JobAcceptedResponse,
    RegenerationBody,
)
from kawaraban_maker.presentation.api.services import GenerationServices

router = APIRouter(prefix="/api/works", tags=["regenerations"])


@router.post("/{work_id}/versions/{number}/regenerations", status_code=202)
async def start_regeneration(
    work_id: UUID, number: int, body: RegenerationBody, request: Request
) -> JobAcceptedResponse:
    """部分再生成を開始する（202）. 進捗は GET /api/generation-jobs/{job_id} で確認する."""
    services: GenerationServices = request.app.state.services
    view = services.start_regeneration.execute(
        RegenerationRequest(work_id, number, body.element, body.instruction)
    )
    return JobAcceptedResponse(job_id=view.job_id, status=view.status)
