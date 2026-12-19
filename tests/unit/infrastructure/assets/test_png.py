"""PNGのサイズ読み取りのテスト."""

import pytest

from kawaraban_maker.infrastructure.assets.png import read_png_size
from tests.fakes.images import PNG_SIGNATURE, a_png


def test_PNGの幅と高さを返す() -> None:
    assert read_png_size(a_png(1536, 2048)) == (1536, 2048)


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"", id="空"),
        pytest.param(PNG_SIGNATURE, id="シグネチャだけ"),
        pytest.param(b"\xff\xd8\xff\xe0" + a_png()[4:], id="シグネチャ不正"),
        pytest.param(a_png()[:20], id="IHDRが途中で切れている"),
        pytest.param(PNG_SIGNATURE + a_png()[33:], id="IHDRがない"),
    ],
)
def test_PNGでないデータはValueErrorになる(data: bytes) -> None:
    with pytest.raises(ValueError, match="PNG"):
        read_png_size(data)


def test_幅か高さが0のPNGはValueErrorになる() -> None:
    with pytest.raises(ValueError, match="PNG"):
        read_png_size(a_png(0, 3))
