"""フロントエンドの静的配信（SPAフォールバック）のテスト."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kawaraban_maker.presentation.api.app import AppOptions, create_app

BASE_URL = "http://127.0.0.1"
INDEX_HTML = "<!doctype html><title>時空報知堂</title>"


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (dist / "assets" / "index-abc.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("秘密", encoding="utf-8")
    return dist


@pytest.fixture
def client(dist: Path) -> TestClient:
    return TestClient(create_app(AppOptions(frontend_dist=dist)), base_url=BASE_URL)


class TestWithFrontendDist:
    @pytest.mark.parametrize("path", ["/", "/works", "/works/abc/versions/2", "/apix"])
    def test_画面のパスではindex_htmlを返す(self, client: TestClient, path: str) -> None:
        response = client.get(path)

        assert response.status_code == 200
        assert response.text == INDEX_HTML
        assert response.headers["content-type"].startswith("text/html")

    @pytest.mark.parametrize(
        ("path", "body"), [("/favicon.svg", "<svg/>"), ("/assets/index-abc.js", "console.log(1)")]
    )
    def test_実在するファイルはそのファイルを返す(
        self, client: TestClient, path: str, body: str
    ) -> None:
        response = client.get(path)

        assert response.status_code == 200
        assert response.text == body

    @pytest.mark.parametrize("path", ["/api", "/api/", "/api/unknown"])
    def test_apiのパスはindex_htmlではなく404のjsonを返す(
        self, client: TestClient, path: str
    ) -> None:
        response = client.get(path)

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"

    @pytest.mark.parametrize(
        "path",
        ["/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt", "/%00", "/a%00b"],
    )
    def test_dist配下外や不正なパスでもファイルを漏らさず500にならない(
        self, client: TestClient, path: str
    ) -> None:
        response = client.get(path)

        assert response.status_code in (200, 404)
        assert "秘密" not in response.text

    @pytest.mark.parametrize("path", ["/assets/missing.js", "/favicon-missing.svg"])
    def test_拡張子付きの存在しないファイルは404になる(self, client: TestClient, path: str) -> None:
        response = client.get(path)

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"

    def test_apiのルートは静的配信より優先される(self, client: TestClient) -> None:
        assert client.get("/api/health").json() == {"status": "ok"}


class TestWithoutFrontendDist:
    def test_distがない場合画面のパスは404になる(self, tmp_path: Path) -> None:
        app = create_app(AppOptions(frontend_dist=tmp_path / "missing"))

        response = TestClient(app, base_url=BASE_URL).get("/works")

        assert response.status_code == 404

    def test_distがない場合ビルドを促す警告をログに出す(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        with caplog.at_level("WARNING"):
            create_app(AppOptions(frontend_dist=tmp_path / "missing"))

        assert "npm run build" in caplog.text
