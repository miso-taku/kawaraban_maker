"""DBバックアップ（BackupManager）のテスト."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from kawaraban_maker.infrastructure.persistence import backup as backup_module
from kawaraban_maker.infrastructure.persistence.backup import BackupManager

NOW = datetime(2026, 12, 19, 12, 34, 56, tzinfo=UTC)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "kawaraban.sqlite3"
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE items (name TEXT)")
        conn.execute("INSERT INTO items VALUES ('黒船')")
        conn.commit()
    return path


@pytest.fixture
def manager(db_path: Path, tmp_path: Path) -> BackupManager:
    return BackupManager(db_path, tmp_path / "backups")


def _names(directory: Path) -> list[str]:
    return sorted(path.name for path in directory.iterdir())


def test_日時入りのファイル名でDBの内容を複製する(manager: BackupManager, tmp_path: Path) -> None:
    created = manager.backup(NOW)

    assert created == tmp_path / "backups" / "kawaraban-20261219-123456.sqlite3"
    with closing(sqlite3.connect(created)) as conn:
        assert conn.execute("SELECT name FROM items").fetchall() == [("黒船",)]


def test_ファイル名の日時はUTCで付ける(manager: BackupManager) -> None:
    jst = NOW.astimezone(timezone(timedelta(hours=9)))

    created = manager.backup(jst)

    assert created is not None
    assert created.name == "kawaraban-20261219-123456.sqlite3"


def test_DBファイルがなければ何もしない(tmp_path: Path) -> None:
    manager = BackupManager(tmp_path / "missing.sqlite3", tmp_path / "backups")

    assert manager.backup(NOW) is None
    assert not (tmp_path / "backups").exists()


def test_同じ秒のバックアップは上書きする(manager: BackupManager, tmp_path: Path) -> None:
    manager.backup(NOW)
    manager.backup(NOW)

    assert _names(tmp_path / "backups") == ["kawaraban-20261219-123456.sqlite3"]


def test_7世代を超えると古いものから削除する(manager: BackupManager, tmp_path: Path) -> None:
    for day in range(8):
        manager.backup(NOW + timedelta(days=day))

    names = _names(tmp_path / "backups")
    assert len(names) == 7
    assert "kawaraban-20261219-123456.sqlite3" not in names
    assert names[-1] == "kawaraban-20261226-123456.sqlite3"


def test_規則に合わないファイルは世代に数えず削除しない(
    manager: BackupManager, tmp_path: Path
) -> None:
    backups = tmp_path / "backups"
    backups.mkdir()
    (backups / "memo.txt").write_text("手動で置いたファイル", encoding="utf-8")
    for day in range(8):
        manager.backup(NOW + timedelta(days=day))

    assert "memo.txt" in _names(backups)
    assert len(_names(backups)) == 8


def test_保持する世代数を指定できる(db_path: Path, tmp_path: Path) -> None:
    manager = BackupManager(db_path, tmp_path / "backups", keep=2)
    for day in range(3):
        manager.backup(NOW + timedelta(days=day))

    assert len(_names(tmp_path / "backups")) == 2


def test_保持する世代数は1以上(db_path: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        BackupManager(db_path, tmp_path / "backups", keep=0)


class TestBackupIfDue:
    def test_バックアップがなければバックアップする(self, manager: BackupManager) -> None:
        assert manager.backup_if_due(NOW) is not None

    def test_前回から24時間未満ならバックアップしない(self, manager: BackupManager) -> None:
        manager.backup(NOW)

        assert manager.backup_if_due(NOW + timedelta(hours=23, minutes=59)) is None

    def test_前回から24時間以上たっていればバックアップする(self, manager: BackupManager) -> None:
        manager.backup(NOW)

        created = manager.backup_if_due(NOW + timedelta(hours=24))

        assert created is not None
        assert created.name == "kawaraban-20261220-123456.sqlite3"

    def test_前回の時刻は最新のバックアップのファイル名から読む(
        self, manager: BackupManager
    ) -> None:
        manager.backup(NOW)
        manager.backup(NOW + timedelta(hours=20))

        assert manager.latest_backup_time() == NOW + timedelta(hours=20)
        assert manager.backup_if_due(NOW + timedelta(hours=30)) is None


def test_複製の途中で失敗しても不完全なファイルを残さない(
    manager: BackupManager, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_copy(source: Path, destination: Path) -> None:
        destination.write_bytes(b"partial")
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(backup_module, "_copy_database", failing_copy)

    with pytest.raises(sqlite3.OperationalError):
        manager.backup(NOW)

    assert _names(tmp_path / "backups") == []
    assert manager.latest_backup_time() is None


def test_時計が戻っても今作ったバックアップは消さない(
    manager: BackupManager, tmp_path: Path
) -> None:
    for day in range(1, 8):
        manager.backup(NOW + timedelta(days=day))

    created = manager.backup(NOW)

    assert created is not None and created.exists()
    assert len(_names(tmp_path / "backups")) == 7
