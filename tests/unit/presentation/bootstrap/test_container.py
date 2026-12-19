"""Composition Root（bootstrap）のテスト."""

import logging
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kawaraban_maker.domain.models.generation_job.job_status import JobStatus, JobStep
from kawaraban_maker.infrastructure.config.settings import Settings
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.sqlite_generation_job_repository import (
    SqliteGenerationJobRepository,
)
from kawaraban_maker.infrastructure.typesetting.browser_pool import BrowserPool
from kawaraban_maker.presentation.bootstrap import container
from tests.fakes.builders import a_running_job


@pytest.fixture(autouse=True)
def isolate_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("OPENAI_API_KEY", "KAWARABAN_DATA_DIR", "KAWARABAN_PORT", "KAWARABAN_FAKE_AI"):
        monkeypatch.delenv(name, raising=False)
    # リポジトリの .env を読まないよう、作業ディレクトリを一時ディレクトリにする
    monkeypatch.chdir(tmp_path)


class TestBuildApp:
    def test_ログディレクトリを作りアプリを返す(self, tmp_path: Path) -> None:
        settings = Settings(data_dir=tmp_path / "data")

        app = container.build_app(settings, frontend_dist=None)

        assert isinstance(app, FastAPI)
        assert (tmp_path / "data" / "logs" / "app.log").exists()

    def test_起動時にDBを作りマイグレーションを適用する(self, tmp_path: Path) -> None:
        settings = Settings(data_dir=tmp_path / "data")

        container.build_app(settings, frontend_dist=None)

        with closing(sqlite3.connect(settings.database_path)) as conn:
            versions = conn.execute("SELECT version FROM schema_migrations").fetchall()
        assert versions == [(1,)]
        assert settings.assets_dir.is_dir()

    def test_既存のDBで再起動してもマイグレーションを重ねない(self, tmp_path: Path) -> None:
        settings = Settings(data_dir=tmp_path / "data")
        container.build_app(settings, frontend_dist=None)

        container.build_app(settings, frontend_dist=None)

        with closing(sqlite3.connect(settings.database_path)) as conn:
            assert conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone() == (1,)

    def test_フェイクaiモードがアプリに引き継がれる(self, tmp_path: Path) -> None:
        settings = Settings(data_dir=tmp_path / "data", fake_ai=True)

        app = container.build_app(settings, frontend_dist=None)

        assert app.state.options.fake_ai is True

    def test_フロントエンドのディレクトリがアプリに引き継がれる(self, tmp_path: Path) -> None:
        app = container.build_app(Settings(data_dir=tmp_path / "data"), frontend_dist=tmp_path)

        assert app.state.options.frontend_dist == tmp_path


class TestBrowsing:
    def test_作品閲覧APIが登録される(self, tmp_path: Path) -> None:
        app = container.build_app(Settings(data_dir=tmp_path / "data"), frontend_dist=None)

        assert app.state.work_services is not None
        with TestClient(app, base_url="http://127.0.0.1") as client:
            assert client.get("/api/works").json() == {"items": []}


def _no_browser() -> BrowserPool:
    """どのブラウザも試さないプール（起動は必ず失敗する）."""
    return BrowserPool(launchers=())


def _poll(client: TestClient, job_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        body: dict[str, Any] = client.get(f"/api/generation-jobs/{job_id}").json()
        if body["status"] in ("succeeded", "failed"):
            return body
        time.sleep(0.05)
    raise AssertionError("ジョブが終わりません")


class TestGeneration:
    def test_起動時に中断されたジョブを失敗にする(self, tmp_path: Path) -> None:
        settings = Settings(data_dir=tmp_path / "data")
        jobs = SqliteGenerationJobRepository(container.prepare_storage(settings))
        interrupted = a_running_job(JobStep.WRITING)
        jobs.save(interrupted)

        container.build_app(settings, frontend_dist=None, browser_pool=_no_browser())

        recovered = jobs.find_by_id(interrupted.id)
        assert recovered is not None
        assert recovered.status is JobStatus.FAILED
        assert recovered.failure is not None
        assert recovered.failure.step is JobStep.WRITING
        assert recovered.failure.retryable

    def test_ブラウザを起動できなくても起動し生成は組版の工程で失敗する(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        settings = Settings(data_dir=tmp_path / "data", fake_ai=True)
        app = container.build_app(settings, frontend_dist=None, browser_pool=_no_browser())

        with (
            caplog.at_level(logging.WARNING),
            TestClient(app, base_url="http://127.0.0.1") as client,
        ):
            response = client.post("/api/generation-jobs", json={"event": "黒船来航"})
            body = _poll(client, response.json()["job_id"])

        assert response.status_code == 202
        assert "ブラウザ" in caplog.text
        assert body["status"] == "failed"
        assert body["failure"] == {
            "step": "typesetting",
            "message": "完成画像を作れませんでした",
            "retryable": True,
        }
        assert body["completed_steps"][:2] == ["researching", "planning"]

    def test_フェイクAIでなければAIが未設定の失敗になる(self, tmp_path: Path) -> None:
        settings = Settings(data_dir=tmp_path / "data")
        app = container.build_app(settings, frontend_dist=None, browser_pool=_no_browser())

        with TestClient(app, base_url="http://127.0.0.1") as client:
            response = client.post("/api/generation-jobs", json={"event": "黒船来航"})
            body = _poll(client, response.json()["job_id"])

        assert body["failure"]["step"] == "researching"
        assert "設定されていません" in body["failure"]["message"]
        assert body["failure"]["retryable"] is False

    def test_フェイクAIのモデル名をジョブの設定に記録する(self, tmp_path: Path) -> None:
        settings = Settings(data_dir=tmp_path / "data", fake_ai=True)
        app = container.build_app(settings, frontend_dist=None, browser_pool=_no_browser())

        with TestClient(app, base_url="http://127.0.0.1") as client:
            job_id = client.post("/api/generation-jobs", json={"event": "黒船来航"}).json()[
                "job_id"
            ]
            _poll(client, job_id)

        jobs = SqliteGenerationJobRepository(SqliteDatabase(settings.database_path))
        job = jobs.find_by_id(UUID(job_id))
        assert job is not None
        assert job.settings.model_names["reporter"] == "fake-reporter"


class TestCreateDefaultApp:
    def test_環境変数の設定でアプリを作る(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("KAWARABAN_DATA_DIR", str(tmp_path / "store"))
        monkeypatch.setenv("KAWARABAN_FAKE_AI", "true")

        app = container.create_default_app()

        assert app.state.options.fake_ai is True
        assert app.state.options.frontend_dist == container.DEFAULT_FRONTEND_DIST
        assert (tmp_path / "store" / "logs" / "app.log").exists()


class TestLoadServerAddress:
    def test_ホストは127_0_0_1でポートは設定値になる(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("KAWARABAN_PORT", "8765")

        assert container.load_server_address() == ("127.0.0.1", 8765)

    def test_既定のフロントエンドのディレクトリはリポジトリのfrontend_distである(self) -> None:
        repo_root = Path(__file__).resolve().parents[4]

        assert repo_root / "frontend" / "dist" == container.DEFAULT_FRONTEND_DIST
