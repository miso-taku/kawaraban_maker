"""起動時のDB初期化（initialize_database）のテスト."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from kawaraban_maker.infrastructure.persistence.backup import BackupManager
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.database_setup import initialize_database
from kawaraban_maker.infrastructure.persistence.migrator import Migrator

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)


@pytest.fixture
def migrations(tmp_path: Path) -> Path:
    directory = tmp_path / "migrations"
    directory.mkdir()
    (directory / "0001_create_a.sql").write_text("CREATE TABLE a (id INTEGER);", encoding="utf-8")
    return directory


class Fixture:
    def __init__(self, tmp_path: Path, migrations: Path) -> None:
        self.database = SqliteDatabase(tmp_path / "kawaraban.sqlite3")
        self.migrator = Migrator(self.database, migrations)
        self.backups_dir = tmp_path / "backups"
        self.backups = BackupManager(self.database.path, self.backups_dir)
        self.migrations = migrations

    def initialize(self, now: datetime) -> list[int]:
        applied = initialize_database(self.database, self.migrator, self.backups, now)
        return [migration.version for migration in applied]

    def backup_count(self) -> int:
        return len(list(self.backups_dir.glob("*.sqlite3"))) if self.backups_dir.exists() else 0


@pytest.fixture
def setup(tmp_path: Path, migrations: Path) -> Fixture:
    return Fixture(tmp_path, migrations)


def test_新しいDBはバックアップせずにマイグレーションを適用する(setup: Fixture) -> None:
    assert setup.initialize(NOW) == [1]
    assert setup.backup_count() == 0


def test_既存のDBに未適用のマイグレーションがあれば適用前にバックアップする(
    setup: Fixture,
) -> None:
    setup.initialize(NOW)
    setup.backups.backup(NOW)
    (setup.migrations / "0002_create_b.sql").write_text("CREATE TABLE b (id INTEGER);", "utf-8")

    applied = setup.initialize(NOW + timedelta(hours=1))

    assert applied == [2]
    assert setup.backup_count() == 2


def test_未適用がなく前回から24時間以上たっていればバックアップする(setup: Fixture) -> None:
    setup.initialize(NOW)

    assert setup.initialize(NOW + timedelta(hours=24)) == []
    assert setup.backup_count() == 1


def test_未適用がなく前回から24時間未満ならバックアップしない(setup: Fixture) -> None:
    setup.initialize(NOW)
    setup.backups.backup(NOW)

    setup.initialize(NOW + timedelta(hours=1))

    assert setup.backup_count() == 1
