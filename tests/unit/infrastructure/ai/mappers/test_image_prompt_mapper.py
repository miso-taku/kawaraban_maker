"""画像生成指示の出力 → 画像生成指示の変換のテスト."""

import pytest

from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.mappers.image_prompt_mapper import map_image_prompt
from kawaraban_maker.infrastructure.ai.schemas.illustrator_output import IllustratorOutput


def test_必須の文言を補った画像生成指示になる() -> None:
    prompt = map_image_prompt(IllustratorOutput(prompt="浦賀沖の黒船と浜の見物人"))

    assert prompt.startswith("浦賀沖の黒船と浜の見物人")
    assert "江戸時代の木版画風" in prompt
    assert "文字・記号・印章を描かない" in prompt


@pytest.mark.parametrize("empty", ["", "  "])
def test_空の指示は形式不正になる(empty: str) -> None:
    with pytest.raises(MalformedOutputError):
        map_image_prompt(IllustratorOutput(prompt=empty))
