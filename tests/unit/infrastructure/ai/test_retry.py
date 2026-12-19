"""AIサービスの例外の分類のテスト."""

import httpx
import openai
import pytest
from pydantic_ai.exceptions import ModelAPIError, ModelHTTPError, UnexpectedModelBehavior

from kawaraban_maker.application.ports.agent_result import AIServiceError
from kawaraban_maker.infrastructure.ai.retry import to_ai_service_error

_REQUEST = httpx.Request("POST", "https://api.openai.com/v1/responses")
SECRET = "sk-secret-key-value"


def _status_error(status: int, code: str | None = None) -> openai.APIStatusError:
    response = httpx.Response(status, request=_REQUEST)
    body = {"error": {"code": code, "message": f"key {SECRET}"}} if code else None
    return openai.APIStatusError(f"error {SECRET}", response=response, body=body)


@pytest.mark.parametrize("status", [429, 500, 502, 503])
def test_一時的なHTTPエラーは再試行できる(status: int) -> None:
    error = to_ai_service_error(ModelHTTPError(status, "gpt-a", None))

    assert isinstance(error, AIServiceError)
    assert error.retryable is True


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_認証や要求の誤りは再試行できない(status: int) -> None:
    assert to_ai_service_error(ModelHTTPError(status, "gpt-a", None)).retryable is False


def test_利用枠の超過は429でも再試行できない() -> None:
    body = {"error": {"code": "insufficient_quota"}}

    error = to_ai_service_error(ModelHTTPError(429, "gpt-a", body))

    assert error.retryable is False
    assert "課金" in error.message or "利用枠" in error.message


def test_接続の失敗は再試行できる() -> None:
    assert to_ai_service_error(ModelAPIError("gpt-a", "Connection error.")).retryable is True


def test_応答の形式不正は再試行できる() -> None:
    assert to_ai_service_error(UnexpectedModelBehavior("bad output")).retryable is True


def test_OpenAI_SDKの接続エラーとタイムアウトは再試行できる() -> None:
    assert to_ai_service_error(openai.APIConnectionError(request=_REQUEST)).retryable is True
    assert to_ai_service_error(openai.APITimeoutError(request=_REQUEST)).retryable is True


def test_OpenAI_SDKのステータスエラーは状態で分類する() -> None:
    assert to_ai_service_error(_status_error(503)).retryable is True
    assert to_ai_service_error(_status_error(401)).retryable is False
    assert to_ai_service_error(_status_error(429, "insufficient_quota")).retryable is False


def test_asyncioのタイムアウトは再試行できる() -> None:
    assert to_ai_service_error(TimeoutError()).retryable is True
    assert to_ai_service_error(TimeoutError()).retryable is True


def test_想定外の例外は再試行できない失敗にする() -> None:
    error = to_ai_service_error(RuntimeError("boom"))

    assert error.retryable is False


@pytest.mark.parametrize(
    "exception",
    [
        ModelHTTPError(401, "gpt-a", {"error": {"message": f"bad key {SECRET}"}}),
        UnexpectedModelBehavior(f"oops {SECRET}"),
        _status_error(401),
        RuntimeError(SECRET),
    ],
)
def test_利用者向けメッセージに内部情報やキーを含めない(exception: Exception) -> None:
    assert SECRET not in to_ai_service_error(exception).message
