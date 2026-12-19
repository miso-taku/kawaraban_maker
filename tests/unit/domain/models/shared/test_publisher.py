"""発行元のテスト."""

import pytest

from kawaraban_maker.domain.models.shared.publisher import Publisher


def test_既定値は時空報知堂になる() -> None:
    assert Publisher.default().name == "時空報知堂"


def test_前後の空白を除いて保持する() -> None:
    assert Publisher("  江戸読売  ").name == "江戸読売"


@pytest.mark.parametrize("name", ["", "  ", "あ" * 31])
def test_空または31文字以上の場合ValueErrorになる(name: str) -> None:
    with pytest.raises(ValueError, match="1〜30文字"):
        Publisher(name)


def test_30文字は受け付ける() -> None:
    assert Publisher("あ" * 30).name == "あ" * 30
