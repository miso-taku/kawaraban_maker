"""品質評価項目・指摘・考証結果（PRD 10.2節）."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from statistics import fmean
from types import MappingProxyType

from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium, MediumSpec

MIN_SCORE = 0
MAX_SCORE = 100


class QualityItem(Enum):
    """品質評価項目."""

    QA11_FACTUAL_CONSISTENCY = "QA-11"  # 史実との整合性（必須）
    QA12_REPORTING_POINT = "QA-12"  # 報道時点（必須）
    QA13_FACT_FICTION_SEPARATION = "QA-13"  # 史実と創作の区別（必須）
    QA14_SOURCE_VALIDITY = "QA-14"  # 参考資料の妥当性（必須）
    QA15_MEDIUM_FIT = "QA-15"  # 媒体との整合性（改善評価）
    QA16_WRITING_STYLE = "QA-16"  # 文体（改善評価）
    QA17_ILLUSTRATION_VALIDITY = "QA-17"  # 挿絵の妥当性（改善評価）
    QA18_APPEAL = "QA-18"  # デザイン・記事の魅力（改善評価）

    @property
    def is_mandatory(self) -> bool:
        return self in MANDATORY_ITEMS


# 自動修正で作り直す構成要素. 発行元・発行日は利用者の入力と暦の計算で決まり、AIは書き直さない。
# 背景はテンプレート既定で、AIでの生成は利用者が部分再生成で指示したときだけ（TBD-07, FR-212）
REVISABLE_ELEMENTS = frozenset(
    {ElementKind.TITLE, ElementKind.HEADLINE, ElementKind.BODY, ElementKind.ILLUSTRATION}
)

MANDATORY_ITEMS = frozenset(
    {
        QualityItem.QA11_FACTUAL_CONSISTENCY,
        QualityItem.QA12_REPORTING_POINT,
        QualityItem.QA13_FACT_FICTION_SEPARATION,
        QualityItem.QA14_SOURCE_VALIDITY,
    }
)


class ReviewVerdict(Enum):
    """判定."""

    PASS = "pass"  # 合格: 組版へ進む
    NEEDS_REVISION = "needs_revision"  # 要修正: 指摘箇所を修正して再考証
    UNFIXABLE = "unfixable"  # 修正不能: 失敗とする


@dataclass(frozen=True)
class Finding:
    """指摘."""

    item: QualityItem
    target: ElementKind | None  # 修正対象の構成要素（特定できない場合は None）
    description: str
    fixable: bool  # 対象箇所の修正で解消できる見込みがあるか

    def __post_init__(self) -> None:
        if not self.description.strip():
            raise ValueError("指摘の内容は必須です")


@dataclass(frozen=True)
class ReviewResult:
    """考証結果. 必須項目の合否と改善項目の点数、指摘."""

    mandatory_passed: Mapping[QualityItem, bool]  # 必須項目（QA-11〜14）の合否
    scores: Mapping[QualityItem, int]  # 改善評価項目の点数（0〜100）
    findings: tuple[Finding, ...]
    reviewed_at: datetime

    def __post_init__(self) -> None:
        if set(self.mandatory_passed) != MANDATORY_ITEMS:
            raise ValueError("必須項目（QA-11〜14）の合否がそろっていません")
        if any(item.is_mandatory for item in self.scores):
            raise ValueError("点数を付けられるのは改善項目（QA-15〜18）だけです")
        if any(not MIN_SCORE <= score <= MAX_SCORE for score in self.scores.values()):
            raise ValueError(f"点数は{MIN_SCORE}〜{MAX_SCORE}で指定してください")
        object.__setattr__(self, "mandatory_passed", MappingProxyType(dict(self.mandatory_passed)))
        object.__setattr__(self, "scores", MappingProxyType(dict(self.scores)))
        object.__setattr__(self, "findings", tuple(self.findings))

    def __hash__(self) -> int:
        return hash(
            (
                frozenset(self.mandatory_passed.items()),
                frozenset(self.scores.items()),
                self.findings,
                self.reviewed_at,
            )
        )

    def __deepcopy__(self, memo: dict[int, object]) -> "ReviewResult":
        return self  # 不変な値オブジェクトなので複製しなくてよい

    def verdict(self, score_threshold: int) -> "ReviewVerdict":
        """合格・要修正・修正不能を判定する（functional-design.md 5.3節）.

        Args:
            score_threshold: 改善項目の平均点の合格しきい値（0〜100）.

        Returns:
            必須項目に不合格があれば、不合格の必須項目への修正不能な指摘の有無で
            修正不能か要修正。すべて合格なら、評価した改善項目の平均点がしきい値以上で
            合格、未満で要修正（改善項目を評価していなければ合格）.

        Raises:
            ValueError: しきい値が0〜100の範囲外の場合.
        """
        if not MIN_SCORE <= score_threshold <= MAX_SCORE:
            raise ValueError(f"しきい値は{MIN_SCORE}〜{MAX_SCORE}で指定してください")
        failed = {item for item, passed in self.mandatory_passed.items() if not passed}
        if failed:
            if any(not f.fixable for f in self.findings if f.item in failed):
                return ReviewVerdict.UNFIXABLE
            return ReviewVerdict.NEEDS_REVISION
        if not self.scores or fmean(self.scores.values()) >= score_threshold:
            return ReviewVerdict.PASS
        return ReviewVerdict.NEEDS_REVISION

    def revision_targets(self, medium: Medium) -> frozenset[ElementKind]:
        """自動修正で再生成する構成要素を返す（functional-design.md 5.3節）.

        指摘の対象を集め、対象のない指摘は記事全体（媒体の表題・見出し・本文）とする。
        自動修正で作り直さない構成要素（発行元・発行日・背景）と媒体仕様にない構成要素は除き、
        何も残らなければ記事全体を対象にする（指摘のない必須不合格も修正を試みる）。
        """
        spec = MediumSpec.of(medium)
        article = frozenset(element for element in spec.elements if element.is_text)
        targets: set[ElementKind] = set()
        for finding in self.findings:
            targets |= article if finding.target is None else {finding.target}
        revisable = frozenset(targets) & REVISABLE_ELEMENTS & spec.elements
        return revisable or article
