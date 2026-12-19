"""永続化の統合テストの共通フィクスチャ."""

from pathlib import Path

import pytest

from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.migrator import Migrator
from tests.fakes.builders import FIXED_NOW


@pytest.fixture
def migrated_database(tmp_path: Path) -> SqliteDatabase:
    """同梱のマイグレーションを適用済みの一時DB."""
    database = SqliteDatabase(tmp_path / "kawaraban.sqlite3")
    Migrator(database).apply(FIXED_NOW)
    return database
