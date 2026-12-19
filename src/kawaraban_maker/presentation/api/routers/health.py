"""ヘルスチェックのエンドポイント."""

from fastapi import APIRouter

from kawaraban_maker.presentation.api.schemas.health_schemas import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def get_health() -> HealthResponse:
    """サーバーの稼働確認."""
    return HealthResponse(status="ok")
