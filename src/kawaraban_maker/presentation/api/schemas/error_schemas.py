"""共通のエラーレスポンス（docs/functional-design.md 8.8節）."""

from typing import Any

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    """エラーの内容."""

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    """すべてのAPIエラーで共通のレスポンス."""

    error: ErrorBody
