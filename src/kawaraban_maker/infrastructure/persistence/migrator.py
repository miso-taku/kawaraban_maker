"""番号付きSQLファイルによるマイグレーション（architecture.md 6.3節）."""

import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from kawaraban_maker.infrastructure.persistence import codecs
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase

DEFAULT_MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_FILE_NAME = re.compile(r"(\d{4})_([a-z0-9_]+)\.sql")
_CREATE_HISTORY = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL
)
"""


class MigrationError(Exception):
    """マイグレーションファイルが不正、または適用に失敗した."""


@dataclass(frozen=True)
class Migration:
    """マイグレーションファイル1つ."""

    version: int
    name: str
    path: Path


class Migrator:
    """未適用のマイグレーションを番号順に、1ファイル1トランザクションで適用する."""

    def __init__(self, database: SqliteDatabase, directory: Path = DEFAULT_MIGRATIONS_DIR) -> None:
        self._database = database
        self._directory = directory

    def pending(self) -> list[Migration]:
        """未適用のマイグレーションを番号順に返す.

        Raises:
            MigrationError: ファイル名が規則（NNNN_名前.sql）に合わない、または番号が重複する場合.
        """
        applied = self._applied_versions()
        return [m for m in self._discover() if m.version not in applied]

    def apply(self, now: datetime) -> list[Migration]:
        """未適用のマイグレーションを適用し、適用したものを返す.

        Raises:
            MigrationError: ファイルが不正、または適用に失敗した場合（失敗したファイルは取り消す）.
        """
        pending = self.pending()
        for migration in pending:
            self._apply_one(migration, now)
        return pending

    def _discover(self) -> list[Migration]:
        migrations: dict[int, Migration] = {}
        for path in sorted(self._directory.glob("*.sql")):
            match = _FILE_NAME.fullmatch(path.name)
            if match is None:
                raise MigrationError(f"マイグレーションのファイル名が規則に合いません: {path.name}")
            version = int(match.group(1))
            if version in migrations:
                raise MigrationError(f"マイグレーションの番号が重複しています: {path.name}")
            migrations[version] = Migration(version, match.group(2), path)
        return [migrations[version] for version in sorted(migrations)]

    def _applied_versions(self) -> set[int]:
        with self._database.transaction() as conn:
            conn.execute(_CREATE_HISTORY)
            rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
        return {row["version"] for row in rows}

    def _apply_one(self, migration: Migration, now: datetime) -> None:
        sql = migration.path.read_text(encoding="utf-8")
        try:
            with self._database.transaction(write=True) as conn:
                for statement in _split_statements(sql):
                    conn.execute(statement)
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                    (migration.version, migration.name, codecs.encode_datetime(now)),
                )
        except sqlite3.Error as exc:
            raise MigrationError(f"{migration.path.name} の適用に失敗しました: {exc}") from exc


def _split_statements(script: str) -> list[str]:
    """SQLスクリプトを文に分ける.

    executescript は実行前に暗黙にコミットしてトランザクションを分断するため使わない。
    文字列リテラル内の「;」は sqlite3.complete_statement が正しく扱う。
    """
    statements: list[str] = []
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statements.append(buffer)
            buffer = ""
    if buffer.strip():
        statements.append(buffer)  # 末尾のコメントや「;」のない文。不正なら実行時に失敗する
    return statements
