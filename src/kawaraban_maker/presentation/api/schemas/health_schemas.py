"""ヘルスチェックのレスポンス."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """サーバーが応答できることを示す."""

    status: Literal["ok"]
