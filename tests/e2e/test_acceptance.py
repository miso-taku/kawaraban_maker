"""受け入れシナリオ（PRD 11章 AC-01〜AC-09）のE2Eテスト.

本番と同じ組み立て（`build_app`）を、フェイクAIモード・一時ディレクトリ・実際のSQLiteと
ブラウザ組版で動かし、HTTP APIだけで操作する。外部APIは呼ばない。
"""

import io
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from kawaraban_maker.infrastructure.config.settings import Settings
from kawaraban_maker.presentation.bootstrap.container import build_app

pytestmark = pytest.mark.typesetting

BASE_URL = "http://127.0.0.1"
TIMEOUT_SECONDS = 60.0


@contextmanager
def running(data_dir: Path) -> Iterator[TestClient]:
    """アプリを起動する（終了で実行中のジョブの取り消しとブラウザの終了が行われる）."""
    app = build_app(Settings(data_dir=data_dir, fake_ai=True), frontend_dist=None)
    with TestClient(app, base_url=BASE_URL) as client:
        yield client


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def client(data_dir: Path) -> Iterator[TestClient]:
    with running(data_dir) as client:
        yield client


def _wait(client: TestClient, job_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        job: dict[str, Any] = client.get(f"/api/generation-jobs/{job_id}").json()
        if job["status"] in {"succeeded", "failed", "cancelled"}:
            return job
        time.sleep(0.1)
    raise AssertionError("ジョブが時間内に終わりませんでした")


def _generate(client: TestClient, event: str = "黒船来航", medium: str = "kawaraban") -> dict:
    response = client.post("/api/generation-jobs", json={"event": event, "medium": medium})
    assert response.status_code == 202
    job = _wait(client, response.json()["job_id"])
    if job["status"] == "failed" and "ブラウザ" in str(job["failure"]):
        pytest.skip("組版に使えるブラウザがありません")
    return job


def _version(client: TestClient, job: dict[str, Any], number: int | None = None) -> dict[str, Any]:
    assert job["status"] == "succeeded", job["failure"]
    result = job["result"]
    number = number or result["version_number"]
    response = client.get(f"/api/works/{result['work_id']}/versions/{number}")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def _image(client: TestClient, version: dict[str, Any]) -> Image.Image:
    response = client.get(version["images"]["finished_url"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    return Image.open(io.BytesIO(response.content))


def _regenerate(client: TestClient, version: dict[str, Any], element: str) -> dict[str, Any]:
    path = f"/api/works/{version['work_id']}/versions/{version['number']}/regenerations"
    response = client.post(path, json={"element": element, "instruction": "もっと印象的に"})
    assert response.status_code == 202
    return _wait(client, response.json()["job_id"])


class TestAC01瓦版の生成:
    def test_記事と背景と挿絵がある瓦版が保存される(self, client: TestClient) -> None:
        version = _version(client, _generate(client))

        assert version["medium"] == "kawaraban"
        assert version["article"]["headline"]
        assert version["article"]["body"]
        assert version["images"]["background_url"] and version["images"]["illustration_url"]
        assert version["review_performed"] is True
        assert _image(client, version).size[0] > 0
        works = client.get("/api/works").json()["items"]
        assert [w["work_id"] for w in works] == [version["work_id"]]


class TestAC02立て札の生成:
    def test_見出しと挿絵のない立て札になる(self, client: TestClient) -> None:
        version = _version(client, _generate(client, medium="tatefuda"))

        assert version["medium"] == "tatefuda"
        assert version["article"]["headline"] is None
        assert version["images"]["illustration_url"] is None


class TestAC03代表日の選定:
    def test_確認なしに日付を決めて記事になる(self, client: TestClient) -> None:
        version = _version(client, _generate(client, event="黒船来航と日米和親条約"))

        assert version["issue_date"]["display_text"]


class TestAC05見出しの再生成:
    def test_見出しだけが更新され元の版が残る(self, client: TestClient) -> None:
        first = _version(client, _generate(client))

        job = _regenerate(client, first, "headline")
        second = _version(client, job)

        assert second["number"] == 2
        assert second["parent_number"] == 1
        assert second["origin"]["kind"] == "regeneration"
        assert second["origin"]["changed_elements"] == ["headline"]
        assert second["article"]["body"] == first["article"]["body"]
        assert second["article"]["title"] == first["article"]["title"]
        assert [v["number"] for v in second["versions"]] == [1, 2]
        original = client.get(f"/api/works/{first['work_id']}/versions/1").json()
        assert original["article"] == first["article"]


class TestAC06画像の再生成:
    @pytest.mark.parametrize("element", ["background", "illustration"])
    def test_対象の画像だけが更新される(self, client: TestClient, element: str) -> None:
        first = _version(client, _generate(client))

        second = _version(client, _regenerate(client, first, element))

        key = f"{element}_url"
        others = {"background_url", "illustration_url"} - {key}
        assert second["images"][key] != first["images"][key]
        assert all(second["images"][other] == first["images"][other] for other in others)
        assert second["article"] == first["article"]
        assert second["images"]["finished_url"] != first["images"]["finished_url"]


class TestAC07PNG:
    def test_ダウンロードした画像は表示と同じ内容(self, client: TestClient) -> None:
        version = _version(client, _generate(client))

        image = _image(client, version)
        thumbnail = client.get(version["images"]["thumbnail_url"])

        assert image.format == "PNG"
        assert image.size[0] >= 1000 or image.size[1] >= 1000
        assert thumbnail.status_code == 200


class TestAC08再起動後の履歴:
    def test_再起動後も作品とバージョンを閲覧でき再編集できる(self, data_dir: Path) -> None:
        with running(data_dir) as first_run:
            first = _version(first_run, _generate(first_run))
            _version(first_run, _regenerate(first_run, first, "body"))

        with running(data_dir) as restarted:
            works = restarted.get("/api/works").json()["items"]
            assert [w["latest_version_number"] for w in works] == [2]
            old = restarted.get(f"/api/works/{first['work_id']}/versions/1").json()
            assert _image(restarted, old).size[0] > 0
            edit = restarted.post(
                f"/api/works/{first['work_id']}/versions/1/edits", json={"title": "黒船、来たる"}
            )
            assert edit.status_code == 201
            assert edit.json()["number"] == 3
            assert edit.json()["origin"]["kind"] == "manual_edit"
            assert edit.json()["article"]["body"] == first["article"]["body"]


class TestAC09歴史解説:
    def test_閲覧中のバージョンに対応した解説を返す(self, client: TestClient) -> None:
        first = _version(client, _generate(client))
        work_id = first["work_id"]
        client.post(
            f"/api/works/{work_id}/versions/1/edits", json={"body": "新しい本文である。" * 20}
        )

        old = client.get(f"/api/works/{work_id}/versions/1/commentary").json()
        edited = client.get(f"/api/works/{work_id}/versions/2/commentary").json()

        assert old["sources"] and edited["sources"]
        assert old["disclaimer"]
        notes = [c["note"] for c in edited["claims"]]
        assert "ユーザーによる編集" in notes
        assert "ユーザーによる編集" not in [c["note"] for c in old["claims"]]


class TestAC10失敗の扱い:
    @pytest.mark.parametrize("event", ["存在しない出来事", "資料不足の出来事"])
    def test_失敗は作品として保存されず理由が返る(self, client: TestClient, event: str) -> None:
        job = _generate(client, event=event)

        assert job["status"] == "failed"
        assert job["failure"]["message"]
        assert client.get("/api/works").json()["items"] == []

    def test_不正な編集は拒否され既存の作品は変わらない(self, client: TestClient) -> None:
        first = _version(client, _generate(client))

        edit = client.post(
            f"/api/works/{first['work_id']}/versions/1/edits", json={"headline": " "}
        )

        assert edit.status_code == 400
        after = client.get(f"/api/works/{first['work_id']}").json()
        assert [v["number"] for v in after["versions"]] == [1]


class TestAC12考証の自動修正:
    def test_考証で修正を求められても自動修正して完成する(self, client: TestClient) -> None:
        job = _generate(client, event="黒船来航（要修正）")

        assert job["status"] == "succeeded"
        assert job["revision_count"] >= 1
