"""組版の文字サイズ調整（functional-design.md 5.5節）."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import ClassVar

from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium, MediumSpec
from kawaraban_maker.domain.models.work.layout_report import TYPESET_TEXT_ELEMENTS, LayoutReport


class FontScaleAction(Enum):
    """文字サイズ調整の判断."""

    ACCEPT = "accept"  # 収まったのでこの倍率で確定する
    RESCALE = "rescale"  # 倍率を下げて描画し直す
    SHORTEN = "shorten"  # 下限でも収まらないので文章の短縮が必要


@dataclass(frozen=True)
class FontScaleDecision:
    """文字サイズ調整の判断と、次に使う（または確定した）倍率."""

    action: FontScaleAction
    scales: Mapping[ElementKind, float]
    elements_to_shorten: frozenset[ElementKind] = frozenset()

    def __post_init__(self) -> None:
        object.__setattr__(self, "scales", MappingProxyType(dict(self.scales)))
        object.__setattr__(self, "elements_to_shorten", frozenset(self.elements_to_shorten))
        is_shorten = self.action is FontScaleAction.SHORTEN
        if is_shorten != bool(self.elements_to_shorten):
            raise ValueError("短縮の対象は短縮の判断のときだけ1つ以上指定します")

    def __hash__(self) -> int:
        return hash((self.action, frozenset(self.scales.items()), self.elements_to_shorten))


class FontScalePolicy:
    """はみ出し・重なりのある要素の文字サイズを刻みごとに下げ、下限でも収まらなければ短縮を求める.

    数値は仮採用（TBD-11）。
    """

    DEFAULT_SCALE: ClassVar[float] = 1.0
    STEP: ClassVar[float] = 0.05
    MIN_SCALE: ClassVar[float] = 0.8

    def initial_scales(self, medium: Medium) -> dict[ElementKind, float]:
        """媒体の、文字を置く構成要素すべてを既定の倍率にする."""
        elements = MediumSpec.of(medium).elements & TYPESET_TEXT_ELEMENTS
        return {element: self.DEFAULT_SCALE for element in sorted(elements, key=_order)}

    def decide(self, report: LayoutReport) -> FontScaleDecision:
        """検査結果から、受け入れ・倍率を下げて再描画・短縮依頼のいずれかを決める."""
        scales = dict(report.applied_font_scale)
        problems = report.problem_elements
        if not problems:
            return FontScaleDecision(FontScaleAction.ACCEPT, scales)
        current = {element: scales.get(element, self.DEFAULT_SCALE) for element in problems}
        at_minimum = frozenset(e for e, scale in current.items() if scale <= self.MIN_SCALE)
        if at_minimum:
            return FontScaleDecision(FontScaleAction.SHORTEN, scales, at_minimum)
        for element, scale in current.items():
            scales[element] = max(round(scale - self.STEP, 2), self.MIN_SCALE)
        return FontScaleDecision(FontScaleAction.RESCALE, scales)


def _order(element: ElementKind) -> int:
    return list(ElementKind).index(element)
