"""OpenAPIスキーマの書き出しスクリプト（フロントエンドの型生成用）のテスト."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "export_openapi.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("export_openapi", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_全ての閲覧と生成のAPIを含むスキーマを返す() -> None:
    schema = _load().build_schema()

    assert {
        "/api/generation-jobs",
        "/api/generation-jobs/{job_id}",
        "/api/generation-jobs/active",
        "/api/works",
        "/api/works/{work_id}/versions/{number}",
        "/api/assets/{asset_id}",
        "/api/works/{work_id}/versions/{number}/regenerations",
        "/api/works/{work_id}/versions/{number}/edits",
    } <= set(schema["paths"])


def test_標準出力にJSONを書き出す(capsys: pytest.CaptureFixture[str]) -> None:
    _load().main()

    assert "/api/works" in json.loads(capsys.readouterr().out)["paths"]
