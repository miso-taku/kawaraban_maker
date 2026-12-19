"""テスト用の画像素材ストア（インメモリ）."""

import hashlib
from uuid import UUID, uuid4

from kawaraban_maker.domain.exceptions import AssetNotFoundError
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin, ImageAsset
from kawaraban_maker.domain.repositories.asset_store import AssetStore
from kawaraban_maker.infrastructure.assets.png import read_png_size


class InMemoryAssetStore(AssetStore):
    def __init__(self) -> None:
        self._files: dict[UUID, bytes] = {}

    def put(
        self, data: bytes, kind: AssetKind, origin: AssetOrigin, prompt: str | None = None
    ) -> ImageAsset:
        width, height = read_png_size(data)
        asset = ImageAsset(
            uuid4(), kind, origin, width, height, hashlib.sha256(data).hexdigest(), prompt
        )
        self._files[asset.asset_id] = bytes(data)
        return asset

    def read(self, asset_id: UUID) -> bytes:
        if asset_id not in self._files:
            raise AssetNotFoundError(f"画像素材 {asset_id} はありません")
        return self._files[asset_id]
