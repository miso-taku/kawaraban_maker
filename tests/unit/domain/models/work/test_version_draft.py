"""バージョンの下書きのテスト."""

from dataclasses import replace

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind
from tests.fakes.builders import (
    a_draft,
    a_research,
    a_settings,
    an_asset,
    an_asset_set,
)


class TestVersionDraftInvariants:
    @pytest.mark.parametrize("medium", list(Medium))
    def test_媒体ごとに妥当な下書きを作れる(self, medium: Medium) -> None:
        draft = a_draft(medium)

        assert draft.medium is medium
        assert draft.needs_rendering is False

    def test_記事と生成設定の媒体が異なる場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="媒体"):
            replace(a_draft(), settings=a_settings(Medium.TATEFUDA))

    def test_発行元と生成設定の発行元が異なる場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="発行元"):
            replace(a_draft(), publisher=Publisher("瓦版屋"))

    def test_瓦版に挿絵がない場合ValueErrorになる(self) -> None:
        assets = replace(an_asset_set(Medium.KAWARABAN), illustration=None)

        with pytest.raises(ValueError, match="挿絵"):
            replace(a_draft(Medium.KAWARABAN), assets=assets)

    def test_立て札に挿絵がある場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="挿絵"):
            replace(a_draft(Medium.TATEFUDA), assets=an_asset_set(Medium.KAWARABAN))

    def test_媒体仕様にない構成要素の記述がある場合ValueErrorになる(self) -> None:
        claim = Claim("見出し", ClaimKind.FICTION, ElementKind.HEADLINE)

        with pytest.raises(ValueError, match="記述"):
            replace(a_draft(Medium.TATEFUDA), research=a_research(claims=(claim,)))

    def test_媒体仕様にない構成要素を由来が変更している場合ValueErrorになる(self) -> None:
        origin = VersionOrigin(VersionOriginKind.MANUAL_EDIT, frozenset({ElementKind.HEADLINE}))

        with pytest.raises(ValueError, match="由来"):
            a_draft(Medium.TATEFUDA, origin=origin)

    def test_新規生成の由来が全構成要素でない場合ValueErrorになる(self) -> None:
        origin = VersionOrigin(VersionOriginKind.INITIAL, frozenset({ElementKind.BODY}))

        with pytest.raises(ValueError, match="新規生成"):
            a_draft(origin=origin)

    def test_部分再生成の下書きは考証結果なしで作れる(self) -> None:
        origin = VersionOrigin(VersionOriginKind.REGENERATION, frozenset({ElementKind.BODY}))

        draft = replace(a_draft(origin=origin), review=None)

        assert draft.review is None


class TestWithRendered:
    def test_新しい完成画像とサムネイルで組版済みにする(self) -> None:
        draft = replace(
            a_draft(
                origin=VersionOrigin(VersionOriginKind.MANUAL_EDIT, frozenset({ElementKind.BODY}))
            ),
            needs_rendering=True,
        )
        composite = an_asset(AssetKind.COMPOSITE)
        thumbnail = an_asset(AssetKind.THUMBNAIL)

        rendered = draft.with_rendered(composite, thumbnail)

        assert rendered.needs_rendering is False
        assert rendered.assets.composite == composite
        assert rendered.assets.thumbnail == thumbnail
        assert rendered.assets.background == draft.assets.background
        assert draft.needs_rendering is True

    def test_種類が異なる素材の場合ValueErrorになる(self) -> None:
        draft = replace(a_draft(), needs_rendering=True)

        with pytest.raises(ValueError, match="種類"):
            draft.with_rendered(an_asset(AssetKind.THUMBNAIL), an_asset(AssetKind.THUMBNAIL))

    @pytest.mark.parametrize("reused", ["composite", "thumbnail"])
    def test_現在と同じ素材を渡した場合ValueErrorになる(self, reused: str) -> None:
        draft = replace(a_draft(), needs_rendering=True)
        composite = (
            draft.assets.composite if reused == "composite" else an_asset(AssetKind.COMPOSITE)
        )
        thumbnail = (
            draft.assets.thumbnail if reused == "thumbnail" else an_asset(AssetKind.THUMBNAIL)
        )

        with pytest.raises(ValueError, match="新しい"):
            draft.with_rendered(composite, thumbnail)


def test_サムネイル側だけ種類が異なる場合ValueErrorになる() -> None:
    draft = replace(a_draft(), needs_rendering=True)

    with pytest.raises(ValueError, match="種類"):
        draft.with_rendered(an_asset(AssetKind.COMPOSITE), an_asset(AssetKind.COMPOSITE))
