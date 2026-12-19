"""OpenAIImageGenerator（画像生成API）のテスト. 外部APIは呼ばない."""

import base64
import io
from types import SimpleNamespace
from typing import Any

import httpx
import openai
import pytest
from PIL import Image

from kawaraban_maker.application.ports.agent_result import AIServiceError
from kawaraban_maker.infrastructure.ai.image_generation import OpenAIImageGenerator

_REQUEST = httpx.Request("POST", "https://api.openai.com/v1/images/generations")


def _png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (10, 20, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


class _Images:
    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def generate(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.response


def _response(b64: str | None, usage: Any = None) -> Any:
    data = [SimpleNamespace(b64_json=b64)] if b64 is not None else []
    return SimpleNamespace(data=data, usage=usage)


def _generator(images: _Images) -> OpenAIImageGenerator:
    client = SimpleNamespace(images=images)
    return OpenAIImageGenerator(client, "gpt-image-1", timeout_seconds=45)  # type: ignore[arg-type]


async def test_PNGを復号して返す() -> None:
    png = _png_bytes()
    images = _Images(_response(base64.b64encode(png).decode()))

    result = await _generator(images).generate("黒船", (1024, 1536))

    assert result.png == png


async def test_モデルとサイズと形式を指定して呼び出す() -> None:
    images = _Images(_response(base64.b64encode(_png_bytes()).decode()))

    await _generator(images).generate("黒船", (1024, 1536))

    call = images.calls[0]
    assert call["model"] == "gpt-image-1"
    assert call["prompt"] == "黒船"
    assert call["size"] == "1024x1536"
    assert call["output_format"] == "png"
    assert call["n"] == 1
    assert call["timeout"] == 45


async def test_応答の利用量のトークン数を返す() -> None:
    usage = SimpleNamespace(input_tokens=120, output_tokens=1056)
    images = _Images(_response(base64.b64encode(_png_bytes()).decode(), usage))

    result = await _generator(images).generate("黒船", (1024, 1024))

    assert (result.input_tokens, result.output_tokens) == (120, 1056)


async def test_利用量がなければ0トークン() -> None:
    images = _Images(_response(base64.b64encode(_png_bytes()).decode()))

    result = await _generator(images).generate("黒船", (1024, 1024))

    assert (result.input_tokens, result.output_tokens) == (0, 0)


@pytest.mark.parametrize("b64", [None, "", "!!!not-base64!!!"])
async def test_画像がない応答は再試行できるエラー(b64: str | None) -> None:
    images = _Images(_response(b64))

    with pytest.raises(AIServiceError) as raised:
        await _generator(images).generate("黒船", (1024, 1024))

    assert raised.value.retryable is True


async def test_PNGでない画像は再試行できるエラー() -> None:
    images = _Images(_response(base64.b64encode(b"GIF89a....").decode()))

    with pytest.raises(AIServiceError) as raised:
        await _generator(images).generate("黒船", (1024, 1024))

    assert raised.value.retryable is True


def _status_error(status: int, code: str | None) -> openai.APIStatusError:
    response = httpx.Response(status, request=_REQUEST)
    body = {"error": {"code": code, "message": "secret sk-xxx"}}
    return openai.APIStatusError("secret sk-xxx", response=response, body=body)


@pytest.mark.parametrize(
    ("error", "retryable"),
    [
        (_status_error(503, None), True),
        (_status_error(401, None), False),
        (_status_error(400, "moderation_blocked"), False),
        (_status_error(400, "content_policy_violation"), False),
        (openai.APIConnectionError(request=_REQUEST), True),
    ],
)
async def test_API異常は再試行の可否つきで分類する(error: Exception, retryable: bool) -> None:
    with pytest.raises(AIServiceError) as raised:
        await _generator(_Images(error=error)).generate("黒船", (1024, 1024))

    assert raised.value.retryable is retryable
    assert "sk-xxx" not in raised.value.message


async def test_内容の拒否は利用者向けに理由を伝える() -> None:
    with pytest.raises(AIServiceError) as raised:
        await _generator(_Images(error=_status_error(400, "moderation_blocked"))).generate(
            "黒船", (1024, 1024)
        )

    assert "拒否" in raised.value.message
