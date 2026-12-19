"""媒体仕様のプロンプト入力のテスト."""

from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.infrastructure.ai.prompts.medium_prompt import render_medium


def test_瓦版は見出しと挿絵と文字数を含む() -> None:
    text = render_medium(Medium.KAWARABAN)

    assert "<medium>kawaraban</medium>" in text
    assert "瓦版" in text
    assert "見出し" in text and "1〜20" in text
    assert "本文" in text and "150〜300" in text
    assert "挿絵あり" in text


def test_立て札は見出しがなく挿絵もない() -> None:
    text = render_medium(Medium.TATEFUDA)

    assert "<medium>tatefuda</medium>" in text
    assert "立て札" in text
    assert "見出しなし" in text
    assert "挿絵なし" in text
    assert "80〜150" in text
