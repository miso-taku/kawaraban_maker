"""考証の出力 → ReviewResult の変換.

合否の判定はドメイン（`ReviewResult.verdict`）が行う。ここでは AI の出力を、ドメインの値の
不変条件に合う形にそろえるだけで、点数や合否を作り替えない（点数は 0〜100 に収める）。
"""

from datetime import datetime

from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium, MediumSpec
from kawaraban_maker.domain.models.shared.review_result import (
    MAX_SCORE,
    MIN_SCORE,
    Finding,
    QualityItem,
    ReviewResult,
)
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.schemas.historical_reviewer_output import (
    FindingOutput,
    HistoricalReviewerOutput,
)


def _target(raw: str | None, medium: Medium, has_illustration: bool) -> ElementKind | None:
    """指摘の対象. 媒体にない・挿絵のない・読み取れない対象は「対象なし」（記事全体）にする."""
    try:
        element = ElementKind((raw or "").strip().lower())
    except ValueError:
        return None
    if not MediumSpec.of(medium).has(element):
        return None
    if element is ElementKind.ILLUSTRATION and not has_illustration:
        return None
    return element


def _finding(item: FindingOutput, medium: Medium, has_illustration: bool) -> Finding | None:
    if not item.description.strip():
        return None
    try:
        quality_item = QualityItem(item.item.strip().upper())
    except ValueError as error:
        raise MalformedOutputError(f"未知の品質項目です: {item.item}") from error
    target = _target(item.target, medium, has_illustration)
    return Finding(quality_item, target, item.description.strip(), item.fixable)


def _scores(output: HistoricalReviewerOutput, has_illustration: bool) -> dict[QualityItem, int]:
    raw = {
        QualityItem.QA15_MEDIUM_FIT: output.qa15,
        QualityItem.QA16_WRITING_STYLE: output.qa16,
        QualityItem.QA17_ILLUSTRATION_VALIDITY: output.qa17 if has_illustration else None,
        QualityItem.QA18_APPEAL: output.qa18,
    }
    return {
        item: min(MAX_SCORE, max(MIN_SCORE, score))
        for item, score in raw.items()
        if score is not None
    }


def map_review_result(
    output: HistoricalReviewerOutput,
    medium: Medium,
    has_illustration: bool,
    reviewed_at: datetime,
) -> ReviewResult:
    """出力から考証結果を作る.

    Raises:
        MalformedOutputError: 指摘の品質項目が未知の場合。
    """
    findings = [_finding(f, medium, has_illustration) for f in output.findings]
    return ReviewResult(
        mandatory_passed={
            QualityItem.QA11_FACTUAL_CONSISTENCY: output.qa11,
            QualityItem.QA12_REPORTING_POINT: output.qa12,
            QualityItem.QA13_FACT_FICTION_SEPARATION: output.qa13,
            QualityItem.QA14_SOURCE_VALIDITY: output.qa14,
        },
        scores=_scores(output, has_illustration),
        findings=tuple(f for f in findings if f is not None),
        reviewed_at=reviewed_at,
    )
