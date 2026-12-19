"""画像素材のエンドポイント（読み取り専用）."""

from uuid import UUID

from fastapi import APIRouter, Request, Response

from kawaraban_maker.presentation.api.responses import png_response
from kawaraban_maker.presentation.api.services import WorkServices

router = APIRouter(prefix="/api/assets", tags=["assets"])


@router.get("/{asset_id}")
def get_asset(asset_id: UUID, request: Request) -> Response:
    """画像素材（サムネイル・背景・挿絵）. パスは識別子だけから決まる."""
    services: WorkServices = request.app.state.work_services
    return png_response(services.get_asset.execute(asset_id))
