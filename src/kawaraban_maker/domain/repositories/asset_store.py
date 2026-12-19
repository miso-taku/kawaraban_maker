"""画像素材ストアのインターフェース."""

from abc import ABC, abstractmethod
from uuid import UUID

from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin, ImageAsset


class AssetStore(ABC):
    """画像素材の保存先. 一度保存した素材は上書きしない（write-once）.

    実装は infrastructure 層（LocalAssetStore）。保存先のパスは asset_id からだけ決め、
    利用者の入力から組み立てない。
    """

    @abstractmethod
    def put(
        self, data: bytes, kind: AssetKind, origin: AssetOrigin, prompt: str | None = None
    ) -> ImageAsset:
        """新しい素材として保存し、ImageAsset を返す（常に新しい asset_id）.

        Raises:
            ValueError: 画像として扱えないデータ、または種類・出どころ・指示の組み合わせが
                不正な場合（何も保存しない）.
        """

    @abstractmethod
    def read(self, asset_id: UUID) -> bytes:
        """素材のバイト列を返す.

        Raises:
            AssetNotFoundError: 素材が保存されていない場合.
        """
