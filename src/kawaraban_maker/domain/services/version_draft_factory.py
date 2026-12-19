"""元バージョンから新しいバージョンの下書きを作るドメインサービス."""

from dataclasses import replace

from kawaraban_maker.domain.exceptions import DomainError, ElementNotInMediumError
from kawaraban_maker.domain.models.shared.generation_settings import GenerationSettings
from kawaraban_maker.domain.models.shared.medium import ElementKind, MediumSpec
from kawaraban_maker.domain.models.work.article import Article
from kawaraban_maker.domain.models.work.image_asset import AssetKind, ImageAssetSet
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.version_draft import ElementChanges, VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind


class VersionDraftFactory:
    """部分再生成・手動編集・画像の差し替えで、元バージョンから下書きを作る（FR-305）."""

    def derive(
        self,
        base: Version,
        changes: ElementChanges,
        kind: VersionOriginKind,
        instruction: str | None = None,
        settings: GenerationSettings | None = None,
    ) -> VersionDraft:
        """指定した構成要素だけを差し替え、それ以外を元バージョンから引き継いだ要組版の下書きを返す.

        Args:
            base: 元バージョン.
            changes: 差し替える構成要素と新しい値.
            kind: 由来の種類（新規生成以外）.
            instruction: 追加指示.
            settings: 新しい生成設定. 省略時は元バージョンの設定の追加指示を置き換える.

        Raises:
            DomainError: 由来が新規生成の場合、追加指示が settings と食い違う場合.
            ElementNotInMediumError: 媒体仕様にない構成要素を変更する場合.
        """
        if kind is VersionOriginKind.INITIAL:
            raise DomainError("新規生成の由来では元バージョンから派生できません")
        spec = MediumSpec.of(base.medium)
        outside = changes.changed_elements - spec.elements
        if outside:
            names = ", ".join(sorted(element.value for element in outside))
            raise ElementNotInMediumError(f"この媒体には {names} がありません")

        publisher = changes.publisher if changes.publisher is not None else base.publisher
        base_settings = _resolve_settings(base, instruction, settings)
        changed_text = frozenset(e for e in changes.changed_elements if e.is_text)
        return VersionDraft(
            article=_replace_article(base.article, changes),
            publisher=publisher,
            issue_date=(
                base.issue_date.with_display_text(changes.issue_date_text)
                if changes.issue_date_text is not None
                else base.issue_date
            ),
            research=base.research.replace_claims(changed_text, changes.claims),
            assets=_replace_assets(base.assets, changes),
            review=None,  # MVPは部分再生成・手動編集で再考証しない
            settings=replace(base_settings, publisher=publisher),
            origin=VersionOrigin(
                kind, changes.changed_elements, base_settings.additional_instruction
            ),
            needs_rendering=True,  # 元の完成画像を仮に引き継ぐため、組版し直すまで保存できない
        )


def _resolve_settings(
    base: Version, instruction: str | None, settings: GenerationSettings | None
) -> GenerationSettings:
    """新しい下書きの生成設定を決める. 由来と設定の追加指示を食い違わせない."""
    if settings is None:
        return base.settings.with_instruction(instruction)
    normalized = settings.with_instruction(instruction).additional_instruction
    if instruction is not None and normalized != settings.additional_instruction:
        raise DomainError("追加指示が生成設定の追加指示と一致しません")
    return settings


def _replace_article(article: Article, changes: ElementChanges) -> Article:
    texts = {
        ElementKind.TITLE: changes.title,
        ElementKind.HEADLINE: changes.headline,
        ElementKind.BODY: changes.body,
    }
    for element, text in texts.items():
        if text is not None:
            article = article.replace_element(element, text)
    return article


def _replace_assets(assets: ImageAssetSet, changes: ElementChanges) -> ImageAssetSet:
    if changes.background is not None:
        assets = assets.replace(AssetKind.BACKGROUND, changes.background)
    if changes.illustration is not None:
        assets = assets.replace(AssetKind.ILLUSTRATION, changes.illustration)
    return assets
