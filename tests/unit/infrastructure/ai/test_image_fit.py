"""PNGを枠のサイズに合わせる処理のテスト."""

import io

import pytest
from PIL import Image

from kawaraban_maker.infrastructure.ai.image_fit import fit_png


def _png(size: tuple[int, int], color: tuple[int, int, int] = (200, 100, 50)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def _size(png: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(png)) as image:
        assert image.format == "PNG"
        return image.size


def test_同じサイズならそのまま返す() -> None:
    png = _png((100, 100))

    assert fit_png(png, (100, 100)) == png


def test_枠のサイズに拡大する() -> None:
    assert _size(fit_png(_png((100, 150)), (300, 400))) == (300, 400)


def test_枠のサイズに縮小する() -> None:
    assert _size(fit_png(_png((1024, 1536)), (300, 400))) == (300, 400)


def test_縦横比が違えば中心を切り抜く() -> None:
    image = Image.new("RGB", (100, 200), (255, 255, 255))
    for x in range(100):
        for y in range(50):
            image.putpixel((x, y), (0, 0, 0))  # 上の端は黒
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    fitted = fit_png(buffer.getvalue(), (100, 100))

    with Image.open(io.BytesIO(fitted)) as result:
        assert result.size == (100, 100)
        assert result.getpixel((50, 0)) == (255, 255, 255)  # 黒い上端は切り抜かれる


@pytest.mark.parametrize("data", [b"", b"not a png"])
def test_画像として読めなければValueError(data: bytes) -> None:
    with pytest.raises(ValueError, match="画像"):
        fit_png(data, (10, 10))


def test_PNG以外の形式はValueError() -> None:
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buffer, format="JPEG")

    with pytest.raises(ValueError, match="PNG"):
        fit_png(buffer.getvalue(), (10, 10))


def test_白黒にしても画像の大きさは変わらない() -> None:
    from kawaraban_maker.infrastructure.ai.image_fit import to_grayscale_png

    result = to_grayscale_png(_png((40, 30)))

    with Image.open(io.BytesIO(result)) as image:
        assert image.format == "PNG"
        assert image.size == (40, 30)
        assert image.mode == "L"


def test_白黒にすると色味が消える() -> None:
    from kawaraban_maker.infrastructure.ai.image_fit import to_grayscale_png

    result = to_grayscale_png(_png((4, 4), (200, 40, 40)))

    with Image.open(io.BytesIO(result)) as image:
        r, g, b = image.convert("RGB").getpixel((0, 0))
        assert r == g == b


def test_白黒にできない画像はValueError() -> None:
    from kawaraban_maker.infrastructure.ai.image_fit import to_grayscale_png

    with pytest.raises(ValueError, match="画像"):
        to_grayscale_png(b"not a png")
