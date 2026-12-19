"""サムネイル作成のテスト."""

import io

import pytest
from PIL import Image

from kawaraban_maker.infrastructure.typesetting.thumbnail import make_thumbnail


def _png(width: int, height: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (200, 180, 150)).save(buffer, format="PNG")
    return buffer.getvalue()


def _size(png: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(png)) as image:
        assert image.format == "PNG"
        return image.size


def test_default_width_is_384_keeping_aspect_ratio() -> None:
    assert _size(make_thumbnail(_png(1536, 2048))) == (384, 512)


def test_custom_width() -> None:
    assert _size(make_thumbnail(_png(1000, 500), width=100)) == (100, 50)


def test_height_is_at_least_one_pixel() -> None:
    assert _size(make_thumbnail(_png(4000, 1), width=10)) == (10, 1)


def test_non_png_is_error() -> None:
    with pytest.raises(ValueError, match="PNG"):
        make_thumbnail(b"not an image")


def test_non_png_image_format_is_error() -> None:
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buffer, format="JPEG")

    with pytest.raises(ValueError, match="PNG"):
        make_thumbnail(buffer.getvalue())


def test_non_positive_width_is_error() -> None:
    with pytest.raises(ValueError, match="幅"):
        make_thumbnail(_png(10, 10), width=0)
