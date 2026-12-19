"""画像素材・画像素材セットのテスト."""

from dataclasses import replace

import pytest

from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.image_asset import (
    AssetKind,
    AssetOrigin,
    ImageAsset,
    ImageAssetSet,
)
from tests.fakes.builders import an_asset, an_asset_set

SHA = "a" * 64


def _asset(
    kind: AssetKind,
    origin: AssetOrigin | None = None,
    prompt: str | None = None,
    width: int = 1536,
    height: int = 2048,
    sha256: str = SHA,
) -> ImageAsset:
    """検証対象の項目を変えた素材を作る（既定値はビルダーと同じ）."""
    base = an_asset(kind, origin)
    return replace(base, prompt=prompt, width=width, height=height, sha256=sha256)


class TestImageAsset:
    def test_AI生成の素材は画像生成指示を持てる(self) -> None:
        asset = _asset(AssetKind.ILLUSTRATION, prompt="黒船の挿絵")

        assert asset.prompt == "黒船の挿絵"

    @pytest.mark.parametrize(
        ("kind", "origin"),
        [
            (AssetKind.COMPOSITE, AssetOrigin.AI_GENERATED),
            (AssetKind.THUMBNAIL, AssetOrigin.USER_UPLOADED),
            (AssetKind.BACKGROUND, AssetOrigin.RENDERED),
            (AssetKind.ILLUSTRATION, AssetOrigin.TEMPLATE_DEFAULT),
        ],
    )
    def test_種類と出どころの組合せが不正な場合ValueErrorになる(
        self, kind: AssetKind, origin: AssetOrigin
    ) -> None:
        with pytest.raises(ValueError, match="出どころ"):
            _asset(kind, origin)

    @pytest.mark.parametrize(
        ("kind", "origin"),
        [
            (AssetKind.BACKGROUND, AssetOrigin.TEMPLATE_DEFAULT),
            (AssetKind.BACKGROUND, AssetOrigin.USER_UPLOADED),
            (AssetKind.ILLUSTRATION, AssetOrigin.USER_UPLOADED),
            (AssetKind.COMPOSITE, AssetOrigin.RENDERED),
        ],
    )
    def test_許可された種類と出どころの組合せを受け付ける(
        self, kind: AssetKind, origin: AssetOrigin
    ) -> None:
        assert _asset(kind, origin).origin is origin

    def test_AI生成以外が画像生成指示を持つ場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="画像生成指示"):
            _asset(AssetKind.COMPOSITE, prompt="指示")

    @pytest.mark.parametrize(("width", "height"), [(0, 10), (10, 0), (-1, 10)])
    def test_サイズが正でない場合ValueErrorになる(self, width: int, height: int) -> None:
        with pytest.raises(ValueError, match="サイズ"):
            _asset(AssetKind.BACKGROUND, width=width, height=height)

    @pytest.mark.parametrize("sha256", ["A" * 64, "a" * 63, "g" * 64, "../" + "a" * 61])
    def test_ハッシュの形式が不正な場合ValueErrorになる(self, sha256: str) -> None:
        with pytest.raises(ValueError, match="ハッシュ"):
            _asset(AssetKind.BACKGROUND, sha256=sha256)


class TestImageAssetSet:
    def _set(self, illustration: ImageAsset | None = None) -> ImageAssetSet:
        return replace(an_asset_set(Medium.TATEFUDA), illustration=illustration)

    def test_挿絵なしのセットを作れる(self) -> None:
        assert self._set().illustration is None

    @pytest.mark.parametrize("slot", ["background", "composite", "thumbnail", "illustration"])
    def test_枠と種類が一致しない素材の場合ValueErrorになる(self, slot: str) -> None:
        values = {
            "background": _asset(AssetKind.BACKGROUND),
            "composite": _asset(AssetKind.COMPOSITE),
            "thumbnail": _asset(AssetKind.THUMBNAIL),
            "illustration": _asset(AssetKind.ILLUSTRATION),
        }
        values[slot] = _asset(AssetKind.THUMBNAIL if slot != "thumbnail" else AssetKind.COMPOSITE)

        with pytest.raises(ValueError, match="種類"):
            ImageAssetSet(**values)

    @pytest.mark.parametrize("kind", list(AssetKind))
    def test_指定した種類の素材だけを差し替える(self, kind: AssetKind) -> None:
        original = self._set(_asset(AssetKind.ILLUSTRATION))
        new_asset = _asset(kind)

        replaced = original.replace(kind, new_asset)

        assert replaced.get(kind) == new_asset
        for other in set(AssetKind) - {kind}:
            assert replaced.get(other) == original.get(other)

    def test_差し替える素材の種類が異なる場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="種類"):
            self._set().replace(AssetKind.BACKGROUND, _asset(AssetKind.ILLUSTRATION))
