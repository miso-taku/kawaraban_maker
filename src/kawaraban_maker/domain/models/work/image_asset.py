"""画像素材・画像素材セット."""

import re
from dataclasses import dataclass, fields, replace
from enum import Enum
from uuid import UUID

_SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")


class AssetKind(Enum):
    """画像素材の種類."""

    BACKGROUND = "background"  # 背景（AI生成 / 差し替え / テンプレート既定）
    ILLUSTRATION = "illustration"  # 挿絵（AI生成 / 差し替え）
    COMPOSITE = "composite"  # 完成画像（組版結果のPNG）
    THUMBNAIL = "thumbnail"  # サムネイル


class AssetOrigin(Enum):
    """画像素材の出どころ."""

    AI_GENERATED = "ai_generated"
    TEMPLATE_DEFAULT = "template_default"  # テンプレート同梱の既定背景（FR-212）
    USER_UPLOADED = "user_uploaded"  # ローカル画像で差し替え（P1）
    RENDERED = "rendered"  # 組版で生成


_ALLOWED_ORIGINS: dict[AssetKind, frozenset[AssetOrigin]] = {
    AssetKind.BACKGROUND: frozenset(
        {AssetOrigin.AI_GENERATED, AssetOrigin.TEMPLATE_DEFAULT, AssetOrigin.USER_UPLOADED}
    ),
    AssetKind.ILLUSTRATION: frozenset({AssetOrigin.AI_GENERATED, AssetOrigin.USER_UPLOADED}),
    AssetKind.COMPOSITE: frozenset({AssetOrigin.RENDERED}),
    AssetKind.THUMBNAIL: frozenset({AssetOrigin.RENDERED}),
}


@dataclass(frozen=True)
class ImageAsset:
    """画像素材. ファイルは一度保存したら変更しない（write-once）."""

    asset_id: UUID
    kind: AssetKind
    origin: AssetOrigin
    width: int
    height: int
    sha256: str  # 内容のハッシュ（小文字16進64桁）
    prompt: str | None = None  # 生成に使った画像生成指示（AI生成のみ）

    def __post_init__(self) -> None:
        if self.origin not in _ALLOWED_ORIGINS[self.kind]:
            raise ValueError(f"{self.kind.value} の出どころに {self.origin.value} は使えません")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("画像のサイズは正の値で指定してください")
        if not _SHA256_PATTERN.fullmatch(self.sha256):
            raise ValueError("画像のハッシュはSHA-256の小文字16進64桁で指定してください")
        if self.prompt is not None and self.origin is not AssetOrigin.AI_GENERATED:
            raise ValueError("画像生成指示を持てるのはAI生成の素材だけです")


_SLOTS: dict[AssetKind, str] = {
    AssetKind.BACKGROUND: "background",
    AssetKind.COMPOSITE: "composite",
    AssetKind.THUMBNAIL: "thumbnail",
    AssetKind.ILLUSTRATION: "illustration",
}


@dataclass(frozen=True)
class ImageAssetSet:
    """バージョンが使う画像素材一式."""

    background: ImageAsset
    composite: ImageAsset
    thumbnail: ImageAsset
    illustration: ImageAsset | None = None

    def __post_init__(self) -> None:
        for slot in fields(self):
            asset = getattr(self, slot.name)
            if asset is not None and _SLOTS[asset.kind] != slot.name:
                raise ValueError(f"{slot.name} に {asset.kind.value} の種類の素材は置けません")

    def get(self, kind: AssetKind) -> ImageAsset | None:
        """指定した種類の素材を返す."""
        asset: ImageAsset | None = getattr(self, _SLOTS[kind])
        return asset

    def replace(self, kind: AssetKind, asset: ImageAsset) -> "ImageAssetSet":
        """指定した種類の素材だけを差し替えた新しいセットを返す."""
        if asset.kind is not kind:
            raise ValueError(f"{kind.value} に {asset.kind.value} の種類の素材は置けません")
        return replace(self, **{_SLOTS[kind]: asset})
