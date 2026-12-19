"""ページ内リクエストのローカル応答のテスト."""

from uuid import uuid4

import pytest

from kawaraban_maker.infrastructure.typesetting.page_router import (
    PAGE_URL,
    LocalResponse,
    resolve,
)
from tests.fakes.images import a_png

ORIGIN = "http://kawaraban.invalid"
HTML = "<!DOCTYPE html><p>紙面</p>"


def _resolve(url: str, assets: dict | None = None) -> LocalResponse | None:
    return resolve(url, HTML, assets or {})


class TestServedResources:
    def test_page_url_returns_rendered_html(self) -> None:
        response = _resolve(PAGE_URL)

        assert response is not None
        assert response.content_type == "text/html; charset=utf-8"
        assert response.body == HTML.encode("utf-8")

    def test_page_url_is_under_local_origin(self) -> None:
        assert f"{ORIGIN}/page.html" == PAGE_URL

    @pytest.mark.parametrize("name", ["base.css", "kawaraban.css", "tatefuda.css"])
    def test_template_css(self, name: str) -> None:
        response = _resolve(f"{ORIGIN}/templates/{name}")

        assert response is not None
        assert response.content_type == "text/css; charset=utf-8"
        assert len(response.body) > 0

    def test_font(self) -> None:
        response = _resolve(f"{ORIGIN}/fonts/NotoSerifJP-VF.ttf")

        assert response is not None
        assert response.content_type == "font/ttf"
        assert len(response.body) > 1_000_000

    @pytest.mark.parametrize("name", ["kawaraban.png", "tatefuda.png"])
    def test_default_background(self, name: str) -> None:
        response = _resolve(f"{ORIGIN}/backgrounds/{name}")

        assert response is not None
        assert response.content_type == "image/png"
        assert response.body.startswith(b"\x89PNG")

    def test_given_asset(self) -> None:
        asset_id = uuid4()
        png = a_png()

        response = _resolve(f"{ORIGIN}/assets/{asset_id}", {asset_id: png})

        assert response == LocalResponse(content_type="image/png", body=png)

    def test_query_string_is_ignored(self) -> None:
        assert _resolve(f"{PAGE_URL}?v=1") is not None


class TestBlockedRequests:
    @pytest.mark.parametrize(
        "url",
        [
            "https://example.com/page.html",
            "http://kawaraban.invalid:8080/page.html",
            "https://kawaraban.invalid/page.html",
            "data:text/html,<p>x</p>",
            "file:///C:/Windows/win.ini",
        ],
    )
    def test_other_origins(self, url: str) -> None:
        assert _resolve(url) is None

    @pytest.mark.parametrize(
        "path",
        [
            "/templates/../template_renderer.py",
            "/templates/%2e%2e/template_renderer.py",
            "/fonts/..%2Ftemplate_renderer.py",
            "/templates/kawaraban.html.j2",
            "/templates/missing.css",
            "/fonts/LICENSE.md",
            "/backgrounds/other.jpg",
            "/index.html",
            "/",
        ],
    )
    def test_unknown_or_traversing_paths(self, path: str) -> None:
        assert _resolve(f"{ORIGIN}{path}") is None

    def test_asset_not_given(self) -> None:
        assert _resolve(f"{ORIGIN}/assets/{uuid4()}", {uuid4(): a_png()}) is None

    def test_asset_with_invalid_id(self) -> None:
        assert _resolve(f"{ORIGIN}/assets/not-a-uuid") is None
