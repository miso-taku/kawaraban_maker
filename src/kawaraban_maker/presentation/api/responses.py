"""画像レスポンス."""

from fastapi import Response

# 画像素材は保存後に変わらない（write-once）ので、ブラウザに長く保持させてよい
_IMMUTABLE_CACHE = "private, max-age=31536000, immutable"


def png_response(content: bytes) -> Response:
    """PNG画像のレスポンスを作る."""
    return Response(
        content=content, media_type="image/png", headers={"Cache-Control": _IMMUTABLE_CACHE}
    )
