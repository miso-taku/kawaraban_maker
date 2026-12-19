"""記事."""

from dataclasses import dataclass, replace

from kawaraban_maker.domain.exceptions import ElementNotInMediumError
from kawaraban_maker.domain.models.shared.medium import ElementKind, LengthRange, Medium, MediumSpec

# 目安を外れるだけでは拒否しない. 上限のこの倍数を超える明らかな異常値だけを拒否する
_ABNORMAL_LENGTH_FACTOR = 2


def _check_not_too_long(text: str | None, length_range: LengthRange | None, label: str) -> None:
    if text is None or length_range is None:
        return
    if len(text) > length_range.maximum * _ABNORMAL_LENGTH_FACTOR:
        raise ValueError(f"{label}が長すぎます")


@dataclass(frozen=True)
class Article:
    """記事. 立て札では body を告知内容として扱う.

    文章表現（改行・字下げ）を変えないよう、入力はそのまま保持する。
    """

    medium: Medium
    title: str  # 表題
    body: str  # 本文 / 告知内容
    headline: str | None  # 見出し（瓦版のみ）

    def __post_init__(self) -> None:
        spec = MediumSpec.of(self.medium)
        if not self.title.strip() or not self.body.strip():
            raise ValueError("表題と本文は必須です")
        if spec.has(ElementKind.HEADLINE) and not (self.headline and self.headline.strip()):
            raise ValueError("瓦版には見出しが必要です")
        if not spec.has(ElementKind.HEADLINE) and self.headline is not None:
            raise ValueError("立て札は見出しを持ちません")
        _check_not_too_long(self.title, spec.title_length, "表題")
        _check_not_too_long(self.headline, spec.headline_length, "見出し")
        _check_not_too_long(self.body, spec.body_length, "本文")

    def replace_element(self, element: ElementKind, text: str) -> "Article":
        """指定した構成要素だけを差し替えた新しい記事を返す（FR-305）.

        Raises:
            ElementNotInMediumError: 媒体仕様にない構成要素（立て札の見出し）。
            ValueError: 文章の構成要素ではない、または差し替え後の記事が不正。
        """
        if not element.is_text:
            raise ValueError(f"{element.value} は記事の構成要素ではありません")
        if not MediumSpec.of(self.medium).has(element):
            raise ElementNotInMediumError(f"この媒体には {element.value} がありません")
        if element is ElementKind.TITLE:
            return replace(self, title=text)
        if element is ElementKind.HEADLINE:
            return replace(self, headline=text)
        return replace(self, body=text)
