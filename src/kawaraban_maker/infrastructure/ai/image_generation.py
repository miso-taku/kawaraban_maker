"""画像生成（OpenAI の画像生成API）."""

import base64
import binascii
from dataclasses import dataclass
from typing import Literal

from openai import AsyncOpenAI

from kawaraban_maker.application.ports.agent_result import AIServiceError
from kawaraban_maker.infrastructure.ai.retry import to_ai_service_error

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_NO_IMAGE = "画像を生成できませんでした。もう一度お試しください"


@dataclass(frozen=True)
class GeneratedPng:
    """画像生成APIが返したPNGと、その利用量（トークン数）."""

    png: bytes
    input_tokens: int = 0
    output_tokens: int = 0


class OpenAIImageGenerator:
    """OpenAI の画像生成APIでPNGを生成する."""

    def __init__(
        self,
        client: AsyncOpenAI,
        model_name: str,
        timeout_seconds: float,
        quality: Literal["low", "medium", "high"] = "medium",
    ) -> None:
        self._client = client
        self._model_name = model_name
        self._timeout = timeout_seconds
        self._quality = quality

    async def generate(self, prompt: str, size: tuple[int, int]) -> GeneratedPng:
        """画像を1枚生成する.

        Raises:
            AIServiceError: API異常、または画像が返らない・PNGでない場合。
        """
        try:
            response = await self._client.images.generate(
                model=self._model_name,
                prompt=prompt,
                size=f"{size[0]}x{size[1]}",
                quality=self._quality,
                output_format="png",
                n=1,
                timeout=self._timeout,
            )
        except Exception as error:
            raise to_ai_service_error(error) from error
        png = self._decode(response)
        usage = getattr(response, "usage", None)
        return GeneratedPng(
            png,
            int(getattr(usage, "input_tokens", 0) or 0),
            int(getattr(usage, "output_tokens", 0) or 0),
        )

    @staticmethod
    def _decode(response: object) -> bytes:
        data = getattr(response, "data", None) or []
        encoded = getattr(data[0], "b64_json", None) if data else None
        if not encoded:
            raise AIServiceError(_NO_IMAGE, retryable=True)
        try:
            png = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as error:
            raise AIServiceError(_NO_IMAGE, retryable=True) from error
        if not png.startswith(_PNG_SIGNATURE):
            raise AIServiceError(_NO_IMAGE, retryable=True)
        return png
