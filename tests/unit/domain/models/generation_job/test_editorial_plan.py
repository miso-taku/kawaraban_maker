"""編集方針のテスト."""

import pytest

from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.shared.medium import Medium


def _plan(medium: Medium = Medium.KAWARABAN, **overrides: object) -> EditorialPlan:
    values: dict[str, object] = {
        "medium": medium,
        "angle": "異国船の来航に驚く江戸の人々の目線で伝える",
        "key_facts": ("浦賀沖に四隻の艦隊が来航した",),
        "illustration_direction": (
            "沖に浮かぶ黒船と浜の見物人" if medium is Medium.KAWARABAN else None
        ),
    }
    values.update(overrides)
    return EditorialPlan(**values)  # type: ignore[arg-type]


def test_瓦版の編集方針は伝え方_採用する事実_挿絵の構図方針を持つ() -> None:
    plan = _plan()

    assert plan.medium is Medium.KAWARABAN
    assert plan.key_facts == ("浦賀沖に四隻の艦隊が来航した",)
    assert plan.illustration_direction == "沖に浮かぶ黒船と浜の見物人"


def test_立て札の編集方針は挿絵の構図方針を持たない() -> None:
    assert _plan(Medium.TATEFUDA).illustration_direction is None


def test_瓦版で挿絵の構図方針がなければ作れない() -> None:
    with pytest.raises(ValueError, match="構図"):
        _plan(illustration_direction=None)


def test_瓦版で挿絵の構図方針が空白だけなら作れない() -> None:
    with pytest.raises(ValueError, match="構図"):
        _plan(illustration_direction="  ")


def test_立て札に挿絵の構図方針を持たせると作れない() -> None:
    with pytest.raises(ValueError, match="構図"):
        _plan(Medium.TATEFUDA, illustration_direction="黒船")


def test_伝え方が空なら作れない() -> None:
    with pytest.raises(ValueError, match="伝え方"):
        _plan(angle=" ")


def test_採用する事実がなければ作れない() -> None:
    with pytest.raises(ValueError, match="事実"):
        _plan(key_facts=())


def test_空の事実を含むと作れない() -> None:
    with pytest.raises(ValueError, match="事実"):
        _plan(key_facts=("浦賀沖に来航", " "))


def test_事実の一覧はタプルで保持する() -> None:
    facts = ["浦賀沖に来航"]

    plan = _plan(key_facts=facts)
    facts.append("追加")

    assert plan.key_facts == ("浦賀沖に来航",)
