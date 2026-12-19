"""SQLite・ローカルの素材ストアに保存した作品を、組み立てたアプリから読み出す統合テスト."""

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.infrastructure.assets.local_asset_store import LocalAssetStore
from kawaraban_maker.infrastructure.config.settings import Settings
from kawaraban_maker.infrastructure.persistence.sqlite_work_repository import SqliteWorkRepository
from kawaraban_maker.infrastructure.typesetting.browser_pool import BrowserPool
from kawaraban_maker.presentation.bootstrap import container
from tests.fakes.builders import a_work
from tests.fakes.images import a_png

BASE_URL = "http://127.0.0.1"


@pytest.fixture(autouse=True)
def isolate_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("OPENAI_API_KEY", "KAWARABAN_DATA_DIR", "KAWARABAN_PORT", "KAWARABAN_FAKE_AI"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


def _save_work(settings: Settings) -> Work:
    """素材ストアに画像を、DBに作品を保存する（アプリ起動前の状態）."""
    database = container.prepare_storage(settings)
    assets = LocalAssetStore(settings.assets_dir)
    base = a_work()
    version = base.version(1)
    stored = {
        "background": assets.put(a_png(), AssetKind.BACKGROUND, AssetOrigin.AI_GENERATED),
        "illustration": assets.put(a_png(), AssetKind.ILLUSTRATION, AssetOrigin.AI_GENERATED),
        "composite": assets.put(a_png(8, 12), AssetKind.COMPOSITE, AssetOrigin.RENDERED),
        "thumbnail": assets.put(a_png(2, 3), AssetKind.THUMBNAIL, AssetOrigin.RENDERED),
    }
    draft = replace(version.draft, assets=replace(version.assets, **stored))
    work = Work.reconstruct(
        base.id, base.event_query, base.medium, base.created_at, [replace(version, draft=draft)]
    )
    SqliteWorkRepository(database).save(work)
    return work


def _client(settings: Settings) -> TestClient:
    app = container.build_app(settings, frontend_dist=None, browser_pool=BrowserPool(launchers=()))
    return TestClient(app, base_url=BASE_URL)


def test_保存した作品を一覧からバージョンと画像まで引ける(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", fake_ai=True)
    work = _save_work(settings)

    with _client(settings) as client:
        listed = client.get("/api/works").json()["items"]
        version = client.get(f"/api/works/{work.id}/versions/1").json()
        commentary = client.get(f"/api/works/{work.id}/versions/1/commentary").json()
        finished = client.get(version["images"]["finished_url"])
        thumbnail = client.get(listed[0]["thumbnail_url"])
        background = client.get(version["images"]["background_url"])

    assert [item["work_id"] for item in listed] == [str(work.id)]
    assert version["article"]["title"] == work.version(1).article.title
    assert commentary["official_name"] == work.version(1).research.official_name
    assert finished.status_code == 200
    assert finished.content == a_png(8, 12)
    assert thumbnail.content == a_png(2, 3)
    assert background.content == a_png()


def test_作品がなければ空の一覧を返す(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", fake_ai=True)

    with _client(settings) as client:
        assert client.get("/api/works").json() == {"items": []}
        assert client.get("/api/assets/00000000-0000-4000-8000-000000000000").status_code == 404
