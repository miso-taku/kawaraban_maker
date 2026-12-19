"""作品閲覧のエンドポイント（読み取り専用）.

SQLite・ファイルの読み取りがイベントループ（生成ジョブも同じループで動く）を塞がないよう、
ルートは同期の `def` にして FastAPI のスレッドプールで実行する。
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response

from kawaraban_maker.application.ports.work_query_service import DEFAULT_LIMIT
from kawaraban_maker.presentation.api.responses import png_response
from kawaraban_maker.presentation.api.schemas.work_schemas import (
    CommentaryResponse,
    WorkListResponse,
    WorkResponse,
    WorkVersionResponse,
)
from kawaraban_maker.presentation.api.services import WorkServices

MAX_LIMIT = 200

router = APIRouter(prefix="/api/works", tags=["works"])


def _services(request: Request) -> WorkServices:
    services: WorkServices = request.app.state.work_services
    return services


@router.get("")
def list_works(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> WorkListResponse:
    """作品一覧（新しい順）."""
    return WorkListResponse.of(_services(request).list_works.execute(limit, offset))


@router.get("/{work_id}")
def get_work(work_id: UUID, request: Request) -> WorkResponse:
    """作品とバージョン一覧."""
    return WorkResponse.of(_services(request).get_work.execute(work_id))


@router.get("/{work_id}/versions/{number}")
def get_work_version(work_id: UUID, number: int, request: Request) -> WorkVersionResponse:
    """バージョンの内容."""
    return WorkVersionResponse.of(_services(request).get_version.execute(work_id, number))


@router.get("/{work_id}/versions/{number}/commentary")
def get_commentary(work_id: UUID, number: int, request: Request) -> CommentaryResponse:
    """バージョンの歴史解説."""
    return CommentaryResponse.of(_services(request).get_commentary.execute(work_id, number))


@router.get("/{work_id}/versions/{number}/image.png")
def get_finished_image(work_id: UUID, number: int, request: Request) -> Response:
    """完成画像（PNG）."""
    return png_response(_services(request).download_image.execute(work_id, number))
