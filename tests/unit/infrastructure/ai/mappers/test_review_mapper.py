"""考証の出力 → ReviewResult の変換のテスト."""

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.review_result import (
    MANDATORY_ITEMS,
    QualityItem,
    ReviewResult,
)
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.mappers.review_mapper import map_review_result
from kawaraban_maker.infrastructure.ai.schemas.historical_reviewer_output import (
    FindingOutput,
    HistoricalReviewerOutput,
)
from tests.fakes.builders import FIXED_NOW


def _output(**changes: object) -> HistoricalReviewerOutput:
    base: dict[str, object] = {
        "qa11": True,
        "qa12": True,
        "qa13": True,
        "qa14": True,
        "qa15": 80,
        "qa16": 70,
        "qa17": 60,
        "qa18": 90,
        "findings": [],
    }
    return HistoricalReviewerOutput.model_validate({**base, **changes})


def _map(
    output: HistoricalReviewerOutput, medium: Medium = Medium.KAWARABAN, image: bool = True
) -> ReviewResult:
    return map_review_result(output, medium, image, FIXED_NOW)


def test_必須項目の合否と改善項目の点数と時刻を返す() -> None:
    result = _map(_output(qa12=False))

    assert set(result.mandatory_passed) == MANDATORY_ITEMS
    assert result.mandatory_passed[QualityItem.QA12_REPORTING_POINT] is False
    assert result.mandatory_passed[QualityItem.QA11_FACTUAL_CONSISTENCY] is True
    assert result.scores == {
        QualityItem.QA15_MEDIUM_FIT: 80,
        QualityItem.QA16_WRITING_STYLE: 70,
        QualityItem.QA17_ILLUSTRATION_VALIDITY: 60,
        QualityItem.QA18_APPEAL: 90,
    }
    assert result.reviewed_at == FIXED_NOW


@pytest.mark.parametrize(("given", "expected"), [(150, 100), (-5, 0), (0, 0), (100, 100)])
def test_点数は0から100に収める(given: int, expected: int) -> None:
    assert _map(_output(qa15=given)).scores[QualityItem.QA15_MEDIUM_FIT] == expected


def test_挿絵がなければ挿絵の点数は付けない() -> None:
    result = _map(_output(), image=False)

    assert QualityItem.QA17_ILLUSTRATION_VALIDITY not in result.scores


def test_点数がない項目は評価しない() -> None:
    result = _map(_output(qa16=None, qa18=None))

    assert set(result.scores) == {
        QualityItem.QA15_MEDIUM_FIT,
        QualityItem.QA17_ILLUSTRATION_VALIDITY,
    }


def test_指摘の対象と修正可否を引き継ぐ() -> None:
    finding = FindingOutput(
        item="QA-12", target="body", description="後世の記述がある", fixable=True
    )

    result = _map(_output(qa12=False, findings=[finding]))

    [found] = result.findings
    assert found.item is QualityItem.QA12_REPORTING_POINT
    assert found.target is ElementKind.BODY
    assert found.description == "後世の記述がある"
    assert found.fixable is True


def test_対象が全体や空の指摘は対象なしになる() -> None:
    findings = [
        FindingOutput(item="QA-11", target="whole", description="全体に問題", fixable=True),
        FindingOutput(item="QA-13", target=None, description="区別が曖昧", fixable=False),
    ]

    result = _map(_output(findings=findings))

    assert [f.target for f in result.findings] == [None, None]


def test_媒体にない構成要素への指摘は対象なしになる() -> None:
    finding = FindingOutput(item="QA-16", target="headline", description="見出し", fixable=True)

    result = _map(_output(findings=[finding]), medium=Medium.TATEFUDA)

    assert result.findings[0].target is None


def test_挿絵のない作品の挿絵への指摘は対象なしになる() -> None:
    finding = FindingOutput(item="QA-17", target="illustration", description="絵", fixable=True)

    result = _map(_output(findings=[finding]), image=False)

    assert result.findings[0].target is None


def test_内容のない指摘は捨てる() -> None:
    finding = FindingOutput(item="QA-15", target="body", description="  ", fixable=True)

    assert _map(_output(findings=[finding])).findings == ()


def test_未知の項目の指摘は形式不正になる() -> None:
    finding = FindingOutput(item="QA-99", target="body", description="x", fixable=True)

    with pytest.raises(MalformedOutputError):
        _map(_output(findings=[finding]))
