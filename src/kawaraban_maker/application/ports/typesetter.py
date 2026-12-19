"""組版のポート（functional-design.md 4.3節・5.5節）."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from kawaraban_maker.domain.models.shared.medium import Medium, MediumSpec
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.article import Article
from kawaraban_maker.domain.models.work.image_asset import AssetKind, ImageAsset
from kawaraban_maker.domain.models.work.layout_report import LayoutReport
from kawaraban_maker.domain.services.font_scale_policy import FontScaleAction, FontScaleDecision


class TypesettingError(Exception):
    """組版に失敗した（ブラウザを起動できない、描画・計測の失敗、解像度の不一致）."""


@dataclass(frozen=True)
class TypesetRequest:
    """組版の入力. 固定テンプレートに置く文字と画像."""

    article: Article
    publisher: Publisher
    issue_date_text: str  # 発行日の表記（作品上の暦文字列）
    background: ImageAsset
    illustration: ImageAsset | None

    def __post_init__(self) -> None:
        if not self.issue_date_text.strip():
            raise ValueError("発行日の表記は必須です")
        if self.background.kind is not AssetKind.BACKGROUND:
            raise ValueError("背景には背景の種類の素材を指定してください")
        if self.illustration is not None and self.illustration.kind is not AssetKind.ILLUSTRATION:
            raise ValueError("挿絵には挿絵の種類の素材を指定してください")
        if (self.illustration is not None) != MediumSpec.of(self.medium).has_illustration:
            raise ValueError(f"{self.medium.value} の挿絵の有無が媒体仕様と一致しません")

    @property
    def medium(self) -> Medium:
        return self.article.medium


@dataclass(frozen=True)
class TypesetResult:
    """組版の出力. 最後に描画した完成画像・サムネイルと、その検査結果・文字サイズ調整の判断."""

    composite_png: bytes
    thumbnail_png: bytes
    report: LayoutReport
    decision: FontScaleDecision  # ACCEPT（収まった）または SHORTEN（短縮が必要）

    def __post_init__(self) -> None:
        expected = FontScaleAction.ACCEPT if self.report.is_clean else FontScaleAction.SHORTEN
        if self.decision.action is not expected:
            raise ValueError("組版結果の判断は、収まれば受け入れ、収まらなければ短縮です")


class Typesetter(ABC):
    """固定テンプレートに文字と画像を配置し、完成画像（PNG）を作る."""

    @abstractmethod
    async def typeset(self, request: TypesetRequest) -> TypesetResult:
        """組版する. 文字サイズ調整（FontScalePolicy）まで行い、最後の描画結果を返す.

        Raises:
            AssetNotFoundError: 背景・挿絵の素材が保存されていない場合.
            TypesettingError: 描画できない、または解像度が設定と一致しない場合（QA-04）.
        """

    @abstractmethod
    def default_background(self, medium: Medium) -> bytes:
        """テンプレート既定の背景（和紙・木板）のPNGを返す（FR-212）."""
