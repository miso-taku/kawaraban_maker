"""組版の検査結果."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from kawaraban_maker.domain.models.shared.medium import ElementKind

# 組版で文字を置く構成要素（背景・挿絵は画像なので検査・倍率の対象外）
TYPESET_TEXT_ELEMENTS = frozenset(
    {
        ElementKind.TITLE,
        ElementKind.HEADLINE,
        ElementKind.BODY,
        ElementKind.PUBLISHER,
        ElementKind.ISSUE_DATE,
    }
)


def _ensure_text(elements: frozenset[ElementKind]) -> None:
    if not elements <= TYPESET_TEXT_ELEMENTS:
        raise ValueError("検査の対象は文章を置く構成要素だけです")


@dataclass(frozen=True)
class LayoutReport:
    """組版の検査結果（QA-03, QA-04）. 文字のはみ出し・重なり、適用した倍率、画像の解像度."""

    overflowing_elements: frozenset[ElementKind]  # 枠外にはみ出した構成要素
    overlapping_elements: frozenset[ElementKind]  # 重なった構成要素
    applied_font_scale: Mapping[ElementKind, float]  # 適用した文字サイズの倍率
    width: int
    height: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "overflowing_elements", frozenset(self.overflowing_elements))
        object.__setattr__(self, "overlapping_elements", frozenset(self.overlapping_elements))
        object.__setattr__(
            self, "applied_font_scale", MappingProxyType(dict(self.applied_font_scale))
        )
        _ensure_text(self.overflowing_elements | self.overlapping_elements)
        _ensure_text(frozenset(self.applied_font_scale))
        if any(not 0 < scale <= 1 for scale in self.applied_font_scale.values()):
            raise ValueError("文字サイズの倍率は0より大きく1以下で指定してください")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("画像のサイズは正の値で指定してください")

    def __hash__(self) -> int:
        return hash(
            (
                self.overflowing_elements,
                self.overlapping_elements,
                frozenset(self.applied_font_scale.items()),
                self.width,
                self.height,
            )
        )

    @property
    def is_clean(self) -> bool:
        """はみ出しも重なりもない."""
        return not self.problem_elements

    @property
    def problem_elements(self) -> frozenset[ElementKind]:
        """はみ出しまたは重なりのある構成要素."""
        return self.overflowing_elements | self.overlapping_elements

    def matches_size(self, width: int, height: int) -> bool:
        """画像の解像度が設定値と一致するか（QA-04）."""
        return (self.width, self.height) == (width, height)
