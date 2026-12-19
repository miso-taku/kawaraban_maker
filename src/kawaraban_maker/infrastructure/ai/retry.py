"""AIサービスの例外の分類.

SDK（OpenAI）が指数バックオフで再試行したあとに残った例外を、利用者向けの
`AIServiceError`（再試行の可否つき）にする。メッセージには内部情報やAPIキーを含めない。
再試行の回数・待ち時間は SDK のクライアント設定（`AiConfig.max_retries`）で決める。
"""

from collections.abc import Mapping
from typing import Any

import openai
from pydantic_ai.exceptions import (
    ContentFilterError,
    ModelAPIError,
    ModelHTTPError,
    UnexpectedModelBehavior,
)

from kawaraban_maker.application.ports.agent_result import AIServiceError

_SERVER_ERROR_FROM = 500
_RATE_LIMITED = 429
_QUOTA_CODES = frozenset({"insufficient_quota", "billing_hard_limit_reached"})
_REFUSED_CODES = frozenset({"moderation_blocked", "content_policy_violation"})

_CONNECTION = "AIサービスに接続できませんでした。しばらくしてからもう一度お試しください"
_BUSY = "AIサービスが混み合っています。しばらくしてからもう一度お試しください"
_QUOTA = "AIサービスの利用枠または課金の設定を確認してください"
_AUTH = "AIサービスの認証に失敗しました。APIキーの設定を確認してください"
_REQUEST = "AIサービスが要求を受け付けませんでした。設定を確認してください"
FORMAT_ERROR_MESSAGE = "AIの応答の形式が不正でした。もう一度お試しください"
_FILTERED = "AIサービスが内容を理由に応答を拒否しました。出来事の入力を変えてお試しください"
_REFUSED = "AIサービスが内容を理由に生成を拒否しました。出来事の入力を変えてお試しください"
_UNEXPECTED = "AIの処理で想定外のエラーが発生しました"


def _error_code(body: object) -> str | None:
    if isinstance(body, Mapping):
        inner: Any = body.get("error", body)
        if isinstance(inner, Mapping):
            code = inner.get("code")
            return code if isinstance(code, str) else None
    return None


def _from_status(status: int, body: object) -> AIServiceError:
    if _error_code(body) in _REFUSED_CODES:
        return AIServiceError(_REFUSED, retryable=False)
    if status == _RATE_LIMITED:
        if _error_code(body) in _QUOTA_CODES:
            return AIServiceError(_QUOTA, retryable=False)
        return AIServiceError(_BUSY, retryable=True)
    if status >= _SERVER_ERROR_FROM:
        return AIServiceError(_BUSY, retryable=True)
    if status in (401, 403):
        return AIServiceError(_AUTH, retryable=False)
    return AIServiceError(_REQUEST, retryable=False)


def to_ai_service_error(error: BaseException) -> AIServiceError:
    """例外を `AIServiceError` に分類する."""
    if isinstance(error, AIServiceError):
        return error
    if isinstance(error, ModelHTTPError):
        return _from_status(error.status_code, error.body)
    if isinstance(error, openai.APIStatusError):
        return _from_status(error.status_code, error.body)
    if isinstance(error, ContentFilterError):
        return AIServiceError(_FILTERED, retryable=False)
    if isinstance(error, UnexpectedModelBehavior):
        return AIServiceError(FORMAT_ERROR_MESSAGE, retryable=True)
    if isinstance(error, ModelAPIError | openai.APIConnectionError | TimeoutError):
        return AIServiceError(_CONNECTION, retryable=True)
    return AIServiceError(_UNEXPECTED, retryable=False)
