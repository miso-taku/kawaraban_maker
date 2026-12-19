"""編集長の出力 → EditorialPlan の変換のテスト."""

import pytest

from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.infrastructure.ai.mappers.editorial_plan_mapper import map_editorial_plan
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.schemas.editor_in_chief_output import EditorInChiefOutput


def _output(**overrides: object) -> EditorInChiefOutput:
    values: dict[str, object] = {
        "angle": "江戸の人々の驚きを伝える",
        "key_facts": ["黒船四隻が浦賀沖に来航した", "役人が江戸へ急使を走らせた"],
        "illustration_direction": "浦賀沖の黒船と浜の見物人",
    }
    values.update(overrides)
    return EditorInChiefOutput.model_validate(values)


def test_瓦版は伝え方と事実と挿絵の構図方針を持つ() -> None:
    plan = map_editorial_plan(_output(), Medium.KAWARABAN)

    assert plan.medium is Medium.KAWARABAN
    assert plan.angle == "江戸の人々の驚きを伝える"
    assert plan.key_facts == ("黒船四隻が浦賀沖に来航した", "役人が江戸へ急使を走らせた")
    assert plan.illustration_direction == "浦賀沖の黒船と浜の見物人"


def test_立て札ではAIが返した構図方針を捨てる() -> None:
    plan = map_editorial_plan(_output(), Medium.TATEFUDA)

    assert plan.illustration_direction is None


def test_事実の空白を除き空の事実と重複を捨てる() -> None:
    plan = map_editorial_plan(_output(key_facts=[" 事実A ", "", "事実A", "事実B"]), Medium.TATEFUDA)

    assert plan.key_facts == ("事実A", "事実B")


@pytest.mark.parametrize(
    ("medium", "overrides"),
    [
        (Medium.KAWARABAN, {"angle": " "}),
        (Medium.KAWARABAN, {"key_facts": []}),
        (Medium.KAWARABAN, {"key_facts": ["  "]}),
        (Medium.KAWARABAN, {"illustration_direction": None}),
        (Medium.KAWARABAN, {"illustration_direction": " "}),
    ],
)
def test_方針として成り立たない出力は形式不正になる(
    medium: Medium, overrides: dict[str, object]
) -> None:
    with pytest.raises(MalformedOutputError):
        map_editorial_plan(_output(**overrides), medium)
