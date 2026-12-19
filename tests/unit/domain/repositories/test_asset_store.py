"""画像素材ストアのインターフェースとインメモリ実装のテスト."""

import pytest

from kawaraban_maker.domain.repositories.asset_store import AssetStore
from tests.fakes.in_memory_asset_store import InMemoryAssetStore
from tests.unit.domain.repositories.asset_store_contract import AssetStoreContract


def test_抽象クラスは直接インスタンス化できない() -> None:
    with pytest.raises(TypeError):
        AssetStore()  # type: ignore[abstract]


class TestInMemoryAssetStore(AssetStoreContract):
    @pytest.fixture
    def store(self) -> AssetStore:
        return InMemoryAssetStore()
