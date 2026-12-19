"""画像素材ストアの契約テスト.

実装ごとにこのクラスを継承し、`store` フィクスチャで実装を渡す
（インメモリ実装はここ、ローカルファイル実装は結合テストで使う）。
"""

import hashlib
from uuid import uuid4

import pytest

from kawaraban_maker.domain.exceptions import AssetNotFoundError
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.repositories.asset_store import AssetStore
from tests.fakes.images import a_png


class AssetStoreContract:
    @pytest.fixture
    def store(self) -> AssetStore:
        raise NotImplementedError

    def test_保存した素材を読み出せる(self, store: AssetStore) -> None:
        data = a_png(4, 5)

        asset = store.put(data, AssetKind.COMPOSITE, AssetOrigin.RENDERED)

        assert store.read(asset.asset_id) == data

    def test_保存すると種類と出どころとサイズとハッシュを持つ素材を返す(
        self, store: AssetStore
    ) -> None:
        data = a_png(4, 5)

        asset = store.put(data, AssetKind.ILLUSTRATION, AssetOrigin.AI_GENERATED, "黒船の絵")

        assert asset.kind is AssetKind.ILLUSTRATION
        assert asset.origin is AssetOrigin.AI_GENERATED
        assert asset.prompt == "黒船の絵"
        assert (asset.width, asset.height) == (4, 5)
        assert asset.sha256 == hashlib.sha256(data).hexdigest()

    def test_同じ内容でも保存のたびに新しい識別子になる(self, store: AssetStore) -> None:
        data = a_png()

        first = store.put(data, AssetKind.THUMBNAIL, AssetOrigin.RENDERED)
        second = store.put(data, AssetKind.THUMBNAIL, AssetOrigin.RENDERED)

        assert first.asset_id != second.asset_id

    def test_未登録の識別子を読むとAssetNotFoundErrorになる(self, store: AssetStore) -> None:
        with pytest.raises(AssetNotFoundError):
            store.read(uuid4())

    def test_種類と出どころの組み合わせが不正なら保存しない(self, store: AssetStore) -> None:
        with pytest.raises(ValueError):
            store.put(a_png(), AssetKind.COMPOSITE, AssetOrigin.AI_GENERATED)

    def test_PNGでないデータは保存しない(self, store: AssetStore) -> None:
        with pytest.raises(ValueError, match="PNG"):
            store.put(b"not an image", AssetKind.BACKGROUND, AssetOrigin.USER_UPLOADED)
