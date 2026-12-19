"""アプリケーション層の例外."""

from collections.abc import Iterable
from dataclasses import dataclass

from kawaraban_maker.domain.models.shared.medium import ElementKind


@dataclass(frozen=True)
class FieldError:
    """入力項目ごとの検証エラー. 入力値そのものは含めない."""

    field: str
    message: str


class InvalidInputError(Exception):
    """入力値を値オブジェクトにできない（400 INVALID_INPUT）."""

    def __init__(self, errors: Iterable[FieldError]) -> None:
        self.errors = tuple(errors)
        super().__init__("入力内容が正しくありません")


class JobNotFoundError(Exception):
    """生成ジョブが存在しない（404）."""


class WorkNotFoundError(Exception):
    """作品が存在しない（404）."""


class LayoutOverflowError(Exception):
    """手動編集の文章が組版の枠に収まらない（422 LAYOUT_OVERFLOW）. はみ出した構成要素を持つ."""

    def __init__(self, elements: Iterable[ElementKind]) -> None:
        self.elements = frozenset(elements)
        super().__init__("文章が枠に収まりません")
