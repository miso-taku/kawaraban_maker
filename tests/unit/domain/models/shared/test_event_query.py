"""出来事名のテスト."""

import pytest

from kawaraban_maker.domain.models.shared.event_query import EventQuery


def test_前後の空白を除いて保持する() -> None:
    assert EventQuery("  黒船来航 \n").text == "黒船来航"


@pytest.mark.parametrize("text", ["", "   ", "\n\t"])
def test_空または空白のみの場合ValueErrorになる(text: str) -> None:
    with pytest.raises(ValueError, match="出来事を入力してください"):
        EventQuery(text)


def test_200文字は受け付ける() -> None:
    assert len(EventQuery("あ" * 200).text) == 200


def test_201文字の場合ValueErrorになる() -> None:
    with pytest.raises(ValueError, match="200文字以内"):
        EventQuery("あ" * 201)


def test_前後の空白を除いた長さで判定する() -> None:
    assert len(EventQuery(" " + "あ" * 200 + " ").text) == 200
