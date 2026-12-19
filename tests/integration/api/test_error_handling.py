"""共通エラー形式とHostヘッダー制限のテスト."""

from typing import Any

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from kawaraban_maker.presentation.api.app import AppOptions, create_app

BASE_URL = "http://127.0.0.1"
_SECRET_DETAIL = "内部の詳細 sk-proj-AbCdEf0123456789"


@pytest.fixture
def app() -> FastAPI:
    app = create_app(AppOptions())

    @app.get("/api/_test/boom")
    def boom() -> None:
        raise RuntimeError(_SECRET_DETAIL)

    @app.get("/api/_test/items/{item_id}")
    def item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    return app


def _error(response: Any) -> dict[str, Any]:
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    error: dict[str, Any] = body["error"]
    return error


class TestErrorFormat:
    def test_想定外の例外は500とINTERNAL_ERRORを返し詳細を含めない(self, app: FastAPI) -> None:
        client = TestClient(app, base_url=BASE_URL, raise_server_exceptions=False)

        response = client.get("/api/_test/boom")

        assert response.status_code == 500
        error = _error(response)
        assert error["code"] == "INTERNAL_ERROR"
        assert error["details"] == {}
        assert _SECRET_DETAIL not in response.text
        assert "RuntimeError" not in response.text

    def test_未定義のapiパスは404とNOT_FOUNDを返す(self, app: FastAPI) -> None:
        response = TestClient(app, base_url=BASE_URL).get("/api/unknown")

        assert response.status_code == 404
        assert _error(response)["code"] == "NOT_FOUND"

    def test_許可されていないメソッドは405とMETHOD_NOT_ALLOWEDを返す(self, app: FastAPI) -> None:
        response = TestClient(app, base_url=BASE_URL).post("/api/health")

        assert response.status_code == 405
        assert _error(response)["code"] == "METHOD_NOT_ALLOWED"

    def test_入力検証エラーは400とINVALID_INPUTを返し入力値を含めない(self, app: FastAPI) -> None:
        response = TestClient(app, base_url=BASE_URL).get("/api/_test/items/not-a-number")

        assert response.status_code == 400
        error = _error(response)
        assert error["code"] == "INVALID_INPUT"
        assert error["details"]["errors"][0]["field"] == "path.item_id"
        assert "not-a-number" not in response.text


class TestTrustedHost:
    @pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "127.0.0.1:8000", "localhost:5173"])
    def test_ループバックのホスト名は許可される(self, app: FastAPI, host: str) -> None:
        response = TestClient(app, base_url=BASE_URL).get("/api/health", headers={"Host": host})

        assert response.status_code == 200

    @pytest.mark.parametrize("host", ["evil.example", "localhost.evil.example", "[::1]:8000"])
    def test_許可されていないホスト名は400で拒否される(self, app: FastAPI, host: str) -> None:
        # サーバーは 127.0.0.1（IPv4）でのみ待ち受けるため、IPv6 のループバックも許可しない
        response = TestClient(app, base_url=BASE_URL).get("/api/health", headers={"Host": host})

        assert response.status_code == 400


class TestOtherHttpErrors:
    @pytest.mark.parametrize(
        ("status", "code", "message"),
        [(418, "HTTP_418", "I'm a Teapot"), (499, "HTTP_499", "HTTPエラー")],
    )
    def test_その他のhttpエラーはHTTP_ステータスのコードになる(
        self, status: int, code: str, message: str
    ) -> None:
        app = create_app(AppOptions())

        @app.get("/api/_test/http/{value}")
        def raise_http(value: int) -> None:
            raise HTTPException(status_code=value)

        response = TestClient(app, base_url=BASE_URL).get(f"/api/_test/http/{status}")

        assert response.status_code == status
        error = _error(response)
        assert error["code"] == code
        assert error["message"] == message
