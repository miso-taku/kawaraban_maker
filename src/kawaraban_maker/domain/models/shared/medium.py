"""媒体・構成要素・文字数の目安・媒体仕様."""

from dataclasses import dataclass
from enum import Enum


class Medium(Enum):
    """媒体（出力形式）."""

    KAWARABAN = "kawaraban"  # 瓦版: 庶民向けの報道
    TATEFUDA = "tatefuda"  # 立て札: 公的な告知を模した創作


class ElementKind(Enum):
    """作品の構成要素."""

    TITLE = "title"  # 表題
    HEADLINE = "headline"  # 見出し（瓦版のみ）
    BODY = "body"  # 本文（立て札では「告知内容」と表示）
    PUBLISHER = "publisher"  # 発行元
    ISSUE_DATE = "issue_date"  # 発行日
    BACKGROUND = "background"  # 背景
    ILLUSTRATION = "illustration"  # 挿絵（瓦版のみ）

    @property
    def is_text(self) -> bool:
        """記者が書く文章の構成要素（表題・見出し・本文）か."""
        return self in (ElementKind.TITLE, ElementKind.HEADLINE, ElementKind.BODY)


@dataclass(frozen=True)
class LengthRange:
    """文字数の目安."""

    minimum: int
    maximum: int

    def __post_init__(self) -> None:
        if not 0 <= self.minimum <= self.maximum:
            raise ValueError("文字数の範囲が不正です")

    def contains(self, length: int) -> bool:
        return self.minimum <= length <= self.maximum


_TATEFUDA_ELEMENTS = frozenset(ElementKind) - {ElementKind.HEADLINE, ElementKind.ILLUSTRATION}


@dataclass(frozen=True)
class MediumSpec:
    """媒体仕様. 媒体ごとの構成要素と文字数の目安."""

    medium: Medium
    elements: frozenset[ElementKind]
    title_length: LengthRange
    headline_length: LengthRange | None  # 立て札は None
    body_length: LengthRange

    @staticmethod
    def of(medium: Medium) -> "MediumSpec":
        """媒体に対応する仕様を返す. 数値は仮採用（TBD-11）."""
        if medium is Medium.KAWARABAN:
            return MediumSpec(
                medium=medium,
                elements=frozenset(ElementKind),
                title_length=LengthRange(1, 12),
                headline_length=LengthRange(1, 20),
                body_length=LengthRange(150, 300),
            )
        return MediumSpec(
            medium=medium,
            elements=_TATEFUDA_ELEMENTS,
            title_length=LengthRange(1, 10),
            headline_length=None,
            body_length=LengthRange(80, 150),
        )

    def has(self, element: ElementKind) -> bool:
        return element in self.elements

    @property
    def has_illustration(self) -> bool:
        return self.has(ElementKind.ILLUSTRATION)
