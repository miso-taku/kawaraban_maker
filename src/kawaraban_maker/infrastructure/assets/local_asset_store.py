"""ローカルファイルによる画像素材ストア（write-once）."""

import contextlib
import hashlib
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from uuid import UUID, uuid4

from kawaraban_maker.domain.exceptions import AssetNotFoundError
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin, ImageAsset
from kawaraban_maker.domain.repositories.asset_store import AssetStore
from kawaraban_maker.infrastructure.assets.png import read_png_size


class LocalAssetStore(AssetStore):
    """`{root}/{asset_id の先頭2文字}/{asset_id}.png` に素材を保存する.

    書きかけのファイルを残さないよう一時ファイルに書いてから確定する。確定には、
    既存ファイルを上書きしてしまう os.replace ではなく、既存なら失敗する os.link を使う。
    """

    def __init__(self, root: Path, id_factory: Callable[[], UUID] = uuid4) -> None:
        self._root = root
        self._id_factory = id_factory

    def put(
        self, data: bytes, kind: AssetKind, origin: AssetOrigin, prompt: str | None = None
    ) -> ImageAsset:
        width, height = read_png_size(data)
        sha256 = hashlib.sha256(data).hexdigest()
        # ファイルを書く前に素材を作り、種類と出どころの検証で失敗したら何も書かない
        asset = ImageAsset(self._id_factory(), kind, origin, width, height, sha256, prompt)
        self._write_once(self._path(asset.asset_id), data)
        return asset

    def read(self, asset_id: UUID) -> bytes:
        try:
            return self._path(asset_id).read_bytes()
        except FileNotFoundError as exc:
            raise AssetNotFoundError(f"画像素材 {asset_id} はありません") from exc

    def _path(self, asset_id: UUID) -> Path:
        name = str(asset_id)
        return self._root / name[:2] / f"{name}.png"

    @staticmethod
    def _write_once(path: Path, data: bytes) -> None:
        """一時ファイルに書いてから path に確定する. path が既にあれば FileExistsError."""
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=".png")
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.link(temp_name, path)
        finally:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(temp_name)
