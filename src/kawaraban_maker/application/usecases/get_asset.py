"""画像素材（サムネイル・背景・挿絵）を取得する."""

from uuid import UUID

from kawaraban_maker.domain.repositories.asset_store import AssetStore


class GetAsset:
    def __init__(self, assets: AssetStore) -> None:
        self._assets = assets

    def execute(self, asset_id: UUID) -> bytes:
        """Raises: AssetNotFoundError: 素材が保存されていない場合."""
        return self._assets.read(asset_id)
