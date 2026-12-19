"""品質評価項目・指摘・考証結果のテスト."""

import copy
from datetime import UTC, datetime

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.review_result import (
    MANDATORY_ITEMS,
    Finding,
    QualityItem,
    ReviewResult,
    ReviewVerdict,
)
from tests.fakes.builders import a_finding, a_review

REVIEWED_AT = datetime(2026, 12, 19, tzinfo=UTC)


def _all_passed() -> dict[QualityItem, bool]:
    return dict.fromkeys(MANDATORY_ITEMS, True)


class TestQualityItem:
    def test_QA11から14が必須項目になる(self) -> None:
        assert {item.value for item in QualityItem if item.is_mandatory} == {
            "QA-11",
            "QA-12",
            "QA-13",
            "QA-14",
        }
        assert frozenset(item for item in QualityItem if item.is_mandatory) == MANDATORY_ITEMS


class TestFinding:
    def test_内容が空の場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="指摘の内容"):
            Finding(QualityItem.QA16_WRITING_STYLE, ElementKind.BODY, " ", fixable=True)

    def test_対象の構成要素がない指摘を作れる(self) -> None:
        finding = Finding(QualityItem.QA11_FACTUAL_CONSISTENCY, None, "日付が誤り", fixable=True)

        assert finding.target is None


class TestReviewResult:
    def test_必須項目の合否と改善項目の点数を保持する(self) -> None:
        result = ReviewResult(
            mandatory_passed=_all_passed(),
            scores={QualityItem.QA15_MEDIUM_FIT: 80, QualityItem.QA16_WRITING_STYLE: 0},
            findings=(),
            reviewed_at=REVIEWED_AT,
        )

        assert result.mandatory_passed[QualityItem.QA11_FACTUAL_CONSISTENCY] is True
        assert result.scores[QualityItem.QA15_MEDIUM_FIT] == 80

    def test_必須項目が欠けている場合ValueErrorになる(self) -> None:
        passed = _all_passed()
        del passed[QualityItem.QA14_SOURCE_VALIDITY]

        with pytest.raises(ValueError, match="必須項目"):
            ReviewResult(passed, {}, (), REVIEWED_AT)

    def test_必須項目の合否に改善項目が含まれる場合ValueErrorになる(self) -> None:
        passed = _all_passed()
        passed[QualityItem.QA15_MEDIUM_FIT] = True

        with pytest.raises(ValueError, match="必須項目"):
            ReviewResult(passed, {}, (), REVIEWED_AT)

    def test_必須項目に点数を付けた場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="改善項目"):
            ReviewResult(_all_passed(), {QualityItem.QA11_FACTUAL_CONSISTENCY: 50}, (), REVIEWED_AT)

    @pytest.mark.parametrize("score", [-1, 101])
    def test_点数が0から100の範囲外の場合ValueErrorになる(self, score: int) -> None:
        with pytest.raises(ValueError, match="0〜100"):
            ReviewResult(_all_passed(), {QualityItem.QA18_APPEAL: score}, (), REVIEWED_AT)

    def test_元の辞書を変更しても考証結果は変わらない(self) -> None:
        scores = {QualityItem.QA18_APPEAL: 70}
        result = ReviewResult(_all_passed(), scores, (), REVIEWED_AT)

        scores[QualityItem.QA18_APPEAL] = 10

        assert result.scores[QualityItem.QA18_APPEAL] == 70


class TestReviewResultValueSemantics:
    def test_同じ内容の考証結果は等しくハッシュも一致する(self) -> None:
        assert a_review() == a_review()
        assert hash(a_review()) == hash(a_review())

    def test_考証結果はdeepcopyできる(self) -> None:
        review = a_review()

        assert copy.deepcopy(review) == review


def test_点数の上限100を受け付ける() -> None:
    result = ReviewResult(
        mandatory_passed=_all_passed(),
        scores={QualityItem.QA15_MEDIUM_FIT: 100},
        findings=(),
        reviewed_at=REVIEWED_AT,
    )

    assert result.scores[QualityItem.QA15_MEDIUM_FIT] == 100


class TestReviewVerdict:
    @pytest.mark.parametrize(
        ("average_inputs", "expected"),
        [
            ((59, 59), ReviewVerdict.NEEDS_REVISION),
            ((60, 60), ReviewVerdict.PASS),
            ((61, 61), ReviewVerdict.PASS),
            ((59, 61), ReviewVerdict.PASS),  # 平均60
            ((58, 61), ReviewVerdict.NEEDS_REVISION),  # 平均59.5
        ],
    )
    def test_必須項目が合格の場合は改善項目の平均点としきい値で判定する(
        self, average_inputs: tuple[int, int], expected: ReviewVerdict
    ) -> None:
        first, second = average_inputs
        review = a_review(
            scores={QualityItem.QA15_MEDIUM_FIT: first, QualityItem.QA16_WRITING_STYLE: second}
        )

        assert review.verdict(60) is expected

    def test_改善項目を評価していない場合は必須項目の合格だけで合格になる(self) -> None:
        assert a_review(scores={}).verdict(60) is ReviewVerdict.PASS

    def test_必須項目が合格なら改善項目の修正不能な指摘があっても要修正になる(self) -> None:
        review = a_review(
            scores={QualityItem.QA18_APPEAL: 10},
            findings=(a_finding(QualityItem.QA18_APPEAL, fixable=False),),
        )

        assert review.verdict(60) is ReviewVerdict.NEEDS_REVISION

    def test_必須項目が不合格で指摘がすべて修正可能なら要修正になる(self) -> None:
        review = a_review(
            failed=(QualityItem.QA11_FACTUAL_CONSISTENCY,),
            scores={QualityItem.QA15_MEDIUM_FIT: 100},
            findings=(a_finding(QualityItem.QA11_FACTUAL_CONSISTENCY, fixable=True),),
        )

        assert review.verdict(60) is ReviewVerdict.NEEDS_REVISION

    def test_必須項目が不合格で修正不能な指摘があれば修正不能になる(self) -> None:
        review = a_review(
            failed=(QualityItem.QA14_SOURCE_VALIDITY,),
            findings=(
                a_finding(QualityItem.QA14_SOURCE_VALIDITY, fixable=True),
                a_finding(QualityItem.QA14_SOURCE_VALIDITY, fixable=False),
            ),
        )

        assert review.verdict(60) is ReviewVerdict.UNFIXABLE

    def test_必須項目が不合格で指摘がない場合は要修正になる(self) -> None:
        review = a_review(failed=(QualityItem.QA12_REPORTING_POINT,))

        assert review.verdict(60) is ReviewVerdict.NEEDS_REVISION

    def test_必須項目の不合格は改善項目の満点で補わない(self) -> None:
        review = a_review(
            failed=(QualityItem.QA13_FACT_FICTION_SEPARATION,),
            scores={QualityItem.QA15_MEDIUM_FIT: 100, QualityItem.QA16_WRITING_STYLE: 100},
        )

        assert review.verdict(0) is not ReviewVerdict.PASS

    @pytest.mark.parametrize("threshold", [0, 100])
    def test_しきい値の境界0と100を受け付ける(self, threshold: int) -> None:
        review = a_review(scores={QualityItem.QA15_MEDIUM_FIT: 100})

        assert review.verdict(threshold) is ReviewVerdict.PASS

    @pytest.mark.parametrize("threshold", [-1, 101])
    def test_しきい値が0から100の範囲外の場合ValueErrorになる(self, threshold: int) -> None:
        with pytest.raises(ValueError, match="しきい値"):
            a_review().verdict(threshold)

    def test_不合格の必須項目以外への修正不能な指摘は修正不能の判定に使わない(self) -> None:
        review = a_review(
            failed=(QualityItem.QA11_FACTUAL_CONSISTENCY,),
            findings=(
                a_finding(QualityItem.QA11_FACTUAL_CONSISTENCY, fixable=True),
                a_finding(QualityItem.QA12_REPORTING_POINT, fixable=False),
                a_finding(QualityItem.QA17_ILLUSTRATION_VALIDITY, fixable=False),
            ),
        )

        assert review.verdict(60) is ReviewVerdict.NEEDS_REVISION


class TestRevisionTargets:
    def test_指摘の対象の構成要素を集める(self) -> None:
        review = a_review(
            scores={QualityItem.QA16_WRITING_STYLE: 40},
            findings=(
                a_finding(QualityItem.QA16_WRITING_STYLE, target=ElementKind.HEADLINE),
                a_finding(QualityItem.QA17_ILLUSTRATION_VALIDITY, target=ElementKind.ILLUSTRATION),
            ),
        )

        assert review.revision_targets(Medium.KAWARABAN) == {
            ElementKind.HEADLINE,
            ElementKind.ILLUSTRATION,
        }

    def test_対象のない指摘は記事全体を対象にする(self) -> None:
        review = a_review(findings=(a_finding(QualityItem.QA11_FACTUAL_CONSISTENCY, target=None),))

        assert review.revision_targets(Medium.KAWARABAN) == {
            ElementKind.TITLE,
            ElementKind.HEADLINE,
            ElementKind.BODY,
        }

    def test_立て札の記事全体は見出しを含まない(self) -> None:
        review = a_review(findings=(a_finding(QualityItem.QA11_FACTUAL_CONSISTENCY, target=None),))

        assert review.revision_targets(Medium.TATEFUDA) == {ElementKind.TITLE, ElementKind.BODY}

    def test_再生成できない発行元と発行日は除く(self) -> None:
        review = a_review(
            findings=(
                a_finding(QualityItem.QA12_REPORTING_POINT, target=ElementKind.ISSUE_DATE),
                a_finding(QualityItem.QA15_MEDIUM_FIT, target=ElementKind.BODY),
            )
        )

        assert review.revision_targets(Medium.KAWARABAN) == {ElementKind.BODY}

    def test_媒体仕様にない構成要素は除く(self) -> None:
        review = a_review(
            findings=(
                a_finding(QualityItem.QA17_ILLUSTRATION_VALIDITY, target=ElementKind.ILLUSTRATION),
                a_finding(QualityItem.QA15_MEDIUM_FIT, target=ElementKind.TITLE),
            )
        )

        assert review.revision_targets(Medium.TATEFUDA) == {ElementKind.TITLE}

    def test_背景は自動修正で作り直さず記事全体に読み替える(self) -> None:
        # 新規生成の背景はテンプレート既定（TBD-07）。AIでの背景生成は利用者の指示でだけ行う
        review = a_review(
            findings=(a_finding(QualityItem.QA18_APPEAL, target=ElementKind.BACKGROUND),)
        )

        assert review.revision_targets(Medium.TATEFUDA) == {ElementKind.TITLE, ElementKind.BODY}

    @pytest.mark.parametrize(
        "findings",
        [
            (),
            (a_finding(QualityItem.QA12_REPORTING_POINT, target=ElementKind.PUBLISHER),),
        ],
        ids=["指摘なし", "対象がすべて除外"],
    )
    def test_対象が残らなければ記事全体を対象にする(self, findings: tuple[Finding, ...]) -> None:
        review = a_review(failed=(QualityItem.QA11_FACTUAL_CONSISTENCY,), findings=findings)

        assert review.revision_targets(Medium.TATEFUDA) == {ElementKind.TITLE, ElementKind.BODY}
