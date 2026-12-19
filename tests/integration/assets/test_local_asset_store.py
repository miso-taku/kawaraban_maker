"""ローカルファイルの画像素材ストアのテスト（一時ディレクトリの実ファイルを使う）."""

import os
from pathlib import Path
from uuid import UUID

import pytest

from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.repositories.asset_store import AssetStore
from kawaraban_maker.infrastructure.assets.local_asset_store import LocalAssetStore
from tests.fakes.images import a_png
from tests.unit.domain.repositories.asset_store_contract import AssetStoreContract

FIXED_ID = UUID("3f0c1a2b-0000-4000-8000-000000000000")


def _files(root: Path) -> list[Path]:
    return [path for path in root.rglob("*") if path.is_file()]


class TestLocalAssetStoreContract(AssetStoreContract):
    @pytest.fixture
    def store(self, tmp_path: Path) -> AssetStore:
        return LocalAssetStore(tmp_path / "assets")


def test_識別子の先頭2文字のサブディレクトリにPNGとして保存する(tmp_path: Path) -> None:
    store = LocalAssetStore(tmp_path, id_factory=lambda: FIXED_ID)
    data = a_png(7, 9)

    store.put(data, AssetKind.BACKGROUND, AssetOrigin.TEMPLATE_DEFAULT)

    assert (tmp_path / "3f" / f"{FIXED_ID}.png").read_bytes() == data
    assert _files(tmp_path) == [tmp_path / "3f" / f"{FIXED_ID}.png"]


def test_別のインスタンスからも読み出せる(tmp_path: Path) -> None:
    asset = LocalAssetStore(tmp_path).put(a_png(), AssetKind.THUMBNAIL, AssetOrigin.RENDERED)

    assert LocalAssetStore(tmp_path).read(asset.asset_id) == a_png()


@pytest.mark.parametrize(
    ("data", "kind", "origin"),
    [
        pytest.param(b"not png", AssetKind.BACKGROUND, AssetOrigin.AI_GENERATED, id="PNGでない"),
        pytest.param(a_png(), AssetKind.COMPOSITE, AssetOrigin.AI_GENERATED, id="組み合わせ不正"),
    ],
)
def test_保存できないデータはファイルを残さない(
    tmp_path: Path, data: bytes, kind: AssetKind, origin: AssetOrigin
) -> None:
    store = LocalAssetStore(tmp_path)

    with pytest.raises(ValueError):
        store.put(data, kind, origin)

    assert _files(tmp_path) == []


def test_同じパスのファイルが既にあれば上書きしない(tmp_path: Path) -> None:
    existing = tmp_path / "3f" / f"{FIXED_ID}.png"
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b"original")
    store = LocalAssetStore(tmp_path, id_factory=lambda: FIXED_ID)

    with pytest.raises(FileExistsError):
        store.put(a_png(), AssetKind.THUMBNAIL, AssetOrigin.RENDERED)

    assert existing.read_bytes() == b"original"
    assert _files(tmp_path) == [existing]


def test_確定に失敗しても一時ファイルを残さない(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_link(src: str | os.PathLike[str], dst: str | os.PathLike[str]) -> None:
        raise OSError("disk error")

    monkeypatch.setattr(os, "link", failing_link)
    store = LocalAssetStore(tmp_path)

    with pytest.raises(OSError, match="disk error"):
        store.put(a_png(), AssetKind.THUMBNAIL, AssetOrigin.RENDERED)

    assert _files(tmp_path) == []
