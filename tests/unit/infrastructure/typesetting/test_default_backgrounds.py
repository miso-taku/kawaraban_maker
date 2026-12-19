"""テンプレート既定の背景（和紙・木板）の生成のテスト."""

import hashlib

import pytest

from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.infrastructure.assets.png import read_png_size
from kawaraban_maker.infrastructure.typesetting.default_backgrounds import (
    generate_default_background,
)


@pytest.mark.parametrize("medium", list(Medium))
def test_指定したサイズのPNGを返す(medium: Medium) -> None:
    png = generate_default_background(medium, 96, 128)

    assert read_png_size(png) == (96, 128)


@pytest.mark.parametrize("medium", list(Medium))
def test_何度生成しても同じ画像になる(medium: Medium) -> None:
    first = generate_default_background(medium, 96, 128)
    second = generate_default_background(medium, 96, 128)

    assert hashlib.sha256(first).digest() == hashlib.sha256(second).digest()


def test_瓦版と立て札で異なる画像になる() -> None:
    assert generate_default_background(Medium.KAWARABAN, 96, 128) != generate_default_background(
        Medium.TATEFUDA, 96, 128
    )


@pytest.mark.parametrize(("width", "height"), [(0, 10), (10, 0)])
def test_サイズは正の値(width: int, height: int) -> None:
    with pytest.raises(ValueError):
        generate_default_background(Medium.KAWARABAN, width, height)
