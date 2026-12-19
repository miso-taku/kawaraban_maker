"""SQLite接続（SqliteDatabase）のテスト."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase


@pytest.fixture
def database(tmp_path: Path) -> SqliteDatabase:
    db = SqliteDatabase(tmp_path / "nested" / "test.sqlite3")
    with db.transaction() as conn:
        conn.execute("CREATE TABLE items (name TEXT NOT NULL)")
    return db


def test_親ディレクトリがなければ作りDBファイルを作る(
    database: SqliteDatabase, tmp_path: Path
) -> None:
    assert (tmp_path / "nested" / "test.sqlite3").exists()
    assert database.path == tmp_path / "nested" / "test.sqlite3"


def test_接続にはWALと外部キーとbusy_timeoutが設定される(database: SqliteDatabase) -> None:
    with database.transaction() as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000


def test_行は列名で参照できる(database: SqliteDatabase) -> None:
    with database.transaction() as conn:
        conn.execute("INSERT INTO items VALUES ('a')")
        row = conn.execute("SELECT name FROM items").fetchone()

    assert row["name"] == "a"


def test_正常に抜けるとコミットされる(database: SqliteDatabase) -> None:
    with database.transaction() as conn:
        conn.execute("INSERT INTO items VALUES ('a')")

    with database.transaction() as conn:
        assert conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1


def test_例外で抜けるとロールバックされ例外はそのまま送出される(
    database: SqliteDatabase,
) -> None:
    with pytest.raises(RuntimeError, match="失敗"), database.transaction() as conn:
        conn.execute("INSERT INTO items VALUES ('a')")
        raise RuntimeError("失敗")

    with database.transaction() as conn:
        assert conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0


def test_書き込みトランザクションは開始時に書き込みロックを取る(
    database: SqliteDatabase,
) -> None:
    with (
        database.transaction(write=True),
        closing(sqlite3.connect(database.path, timeout=0)) as other,
        pytest.raises(sqlite3.OperationalError, match="locked"),
    ):
        other.execute("BEGIN IMMEDIATE")


def test_読み取りトランザクションは書き込みロックを取らない(database: SqliteDatabase) -> None:
    with database.transaction(), closing(sqlite3.connect(database.path, timeout=0)) as other:
        other.execute("BEGIN IMMEDIATE")
        other.execute("ROLLBACK")
