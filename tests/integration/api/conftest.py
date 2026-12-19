"""API統合テストの共通フィクスチャ."""

import pytest
from fastapi.testclient import TestClient

from kawaraban_maker.presentation.api.app import AppOptions, create_app

BASE_URL = "http://127.0.0.1"


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(AppOptions()), base_url=BASE_URL)
