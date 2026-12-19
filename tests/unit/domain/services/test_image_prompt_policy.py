"""画像生成指示の必須文言（ImagePromptPolicy）のテスト."""

import pytest

from kawaraban_maker.domain.services.image_prompt_policy import ImagePromptPolicy

STYLE = "江戸時代の木版画風"
NO_TEXT = "文字・記号・印章を描かない"


def test_必須の文言がなければ補う() -> None:
    prompt = ImagePromptPolicy.compose("浦賀沖の黒船と浜の見物人")

    assert prompt.startswith("浦賀沖の黒船と浜の見物人")
    assert STYLE in prompt
    assert NO_TEXT in prompt


def test_すでにある文言は重複させない() -> None:
    original = f"浦賀沖の黒船。{STYLE}に描く。{NO_TEXT}。"

    assert ImagePromptPolicy.compose(original) == original


def test_片方だけなければ足りない文言だけ補う() -> None:
    prompt = ImagePromptPolicy.compose(f"黒船。{STYLE}に描く。")

    assert prompt.count(STYLE) == 1
    assert prompt.count(NO_TEXT) == 1


def test_前後の空白を除く() -> None:
    assert ImagePromptPolicy.compose("  黒船  ").startswith("黒船")


@pytest.mark.parametrize("empty", ["", "   ", "\n"])
def test_空の指示は拒否する(empty: str) -> None:
    with pytest.raises(ValueError, match="画像生成指示"):
        ImagePromptPolicy.compose(empty)


@pytest.mark.parametrize("ending", ["。", "！", "？", "!", "?", "."])
def test_文末の記号で終わる指示に句点を重ねない(ending: str) -> None:
    result = ImagePromptPolicy.compose(f"黒船が浮かぶ{ending}")

    assert f"{ending}。" not in result
    assert result.startswith(f"黒船が浮かぶ{ending}")
    assert ImagePromptPolicy.STYLE in result
    assert ImagePromptPolicy.NO_TEXT in result


def test_空白をはさんだ句点も重ねない() -> None:
    assert "。。" not in ImagePromptPolicy.compose("  黒船が浮かぶ。 ")
