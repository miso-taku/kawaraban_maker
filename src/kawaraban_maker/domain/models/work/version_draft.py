"""バージョンの下書き."""

from dataclasses import dataclass, replace

from kawaraban_maker.domain.models.shared.generation_settings import GenerationSettings
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium, MediumSpec
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.shared.review_result import ReviewResult
from kawaraban_maker.domain.models.work.article import Article
from kawaraban_maker.domain.models.work.claim import Claim
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.domain.models.work.image_asset import AssetKind, ImageAsset, ImageAssetSet
from kawaraban_maker.domain.models.work.issue_date import IssueDate
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind


@dataclass(frozen=True)
class VersionDraft:
    """保存前の新しいバージョンの中身（番号と保存日時以外）."""

    article: Article
    publisher: Publisher
    issue_date: IssueDate
    research: HistoricalResearch
    assets: ImageAssetSet
    review: ReviewResult | None
    settings: GenerationSettings
    origin: VersionOrigin
    needs_rendering: bool = False  # 要組版: 完成画像・サムネイルをまだ組版し直していない

    def __post_init__(self) -> None:
        spec = MediumSpec.of(self.medium)
        if self.settings.medium is not self.medium:
            raise ValueError("記事と生成設定の媒体が一致しません")
        if self.settings.publisher != self.publisher:
            raise ValueError("発行元と生成設定の発行元が一致しません")
        has_illustration = self.assets.illustration is not None
        if has_illustration != spec.has_illustration:
            raise ValueError(f"{self.medium.value} の挿絵の有無が媒体仕様と一致しません")
        if any(not spec.has(claim.target) for claim in self.research.claims):
            raise ValueError("媒体仕様にない構成要素の記述があります")
        if not self.origin.changed_elements <= spec.elements:
            raise ValueError("由来に媒体仕様にない構成要素が含まれています")
        is_initial = self.origin.kind is VersionOriginKind.INITIAL
        if is_initial and self.origin.changed_elements != spec.elements:
            raise ValueError("新規生成の由来は媒体仕様の全構成要素を変更対象にします")

    @property
    def medium(self) -> Medium:
        return self.article.medium

    def with_rendered(self, composite: ImageAsset, thumbnail: ImageAsset) -> "VersionDraft":
        """組版で作った新しい完成画像・サムネイルを設定し、要組版を解除する.

        Raises:
            ValueError: 素材の種類が違う、または現在と同じ素材を渡した場合.
        """
        if composite.kind is not AssetKind.COMPOSITE or thumbnail.kind is not AssetKind.THUMBNAIL:
            raise ValueError("完成画像とサムネイルの種類の素材を指定してください")
        current = (self.assets.composite.asset_id, self.assets.thumbnail.asset_id)
        if composite.asset_id in current or thumbnail.asset_id in current:
            raise ValueError("組版済みにするには新しい完成画像・サムネイルが必要です")
        assets = replace(self.assets, composite=composite, thumbnail=thumbnail)
        return replace(self, assets=assets, needs_rendering=False)


@dataclass(frozen=True)
class ElementChanges:
    """構成要素の変更内容. 値を指定した構成要素だけを差し替える（FR-305）."""

    title: str | None = None
    headline: str | None = None
    body: str | None = None
    publisher: Publisher | None = None
    issue_date_text: str | None = None  # 基準日は変えない（FR-309 はP1）
    background: ImageAsset | None = None
    illustration: ImageAsset | None = None
    claims: tuple[Claim, ...] = ()  # 変更した文章の構成要素の新しい記述

    def __post_init__(self) -> None:
        object.__setattr__(self, "claims", tuple(self.claims))
        if not self.changed_elements:
            raise ValueError("変更する構成要素を1つ以上指定してください")
        if self.background is not None and self.background.kind is not AssetKind.BACKGROUND:
            raise ValueError("背景には背景の種類の素材を指定してください")
        if self.illustration is not None and self.illustration.kind is not AssetKind.ILLUSTRATION:
            raise ValueError("挿絵には挿絵の種類の素材を指定してください")
        changed_text = {element for element in self.changed_elements if element.is_text}
        if any(claim.target not in changed_text for claim in self.claims):
            raise ValueError("記述の対象は変更した文章の構成要素に限ります")

    @property
    def changed_elements(self) -> frozenset[ElementKind]:
        values = {
            ElementKind.TITLE: self.title,
            ElementKind.HEADLINE: self.headline,
            ElementKind.BODY: self.body,
            ElementKind.PUBLISHER: self.publisher,
            ElementKind.ISSUE_DATE: self.issue_date_text,
            ElementKind.BACKGROUND: self.background,
            ElementKind.ILLUSTRATION: self.illustration,
        }
        return frozenset(element for element, value in values.items() if value is not None)
