"""漢数字のテスト."""

import pytest

from kawaraban_maker.domain.services.kanji_numeral import to_digit_kanji, to_positional_kanji


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        (1, "一"),
        (9, "九"),
        (10, "十"),
        (11, "十一"),
        (20, "二十"),
        (22, "二十二"),
        (64, "六十四"),
        (100, "百"),
        (105, "百五"),
        (1000, "千"),
        (1868, "千八百六十八"),
        (2019, "二千十九"),
        (9999, "九千九百九十九"),
    ],
)
def test_位取りありの漢数字にする(number: int, expected: str) -> None:
    assert to_positional_kanji(number) == expected


@pytest.mark.parametrize("number", [0, -1, 10000])
def test_位取りありは1から9999の範囲外でValueErrorになる(number: int) -> None:
    with pytest.raises(ValueError, match="1〜9999"):
        to_positional_kanji(number)


@pytest.mark.parametrize(
    ("number", "expected"),
    [(0, "〇"), (7, "七"), (600, "六〇〇"), (1853, "一八五三"), (2560, "二五六〇")],
)
def test_位取りなしの漢数字にする(number: int, expected: str) -> None:
    assert to_digit_kanji(number) == expected


def test_位取りなしは負の数でValueErrorになる() -> None:
    with pytest.raises(ValueError, match="0以上"):
        to_digit_kanji(-1)
