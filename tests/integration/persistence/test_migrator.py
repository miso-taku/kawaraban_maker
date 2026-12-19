"""マイグレーション（Migrator）のテスト."""

from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.migrator import MigrationError, Migrator

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)


@pytest.fixture
def database(tmp_path: Path) -> SqliteDatabase:
    return SqliteDatabase(tmp_path / "test.sqlite3")


@pytest.fixture
def migrations(tmp_path: Path) -> Path:
    directory = tmp_path / "migrations"
    directory.mkdir()
    (directory / "0001_create_a.sql").write_text("CREATE TABLE a (id INTEGER);", encoding="utf-8")
    (directory / "0002_create_b.sql").write_text(
        "CREATE TABLE b (id INTEGER);\nINSERT INTO a VALUES (1);", encoding="utf-8"
    )
    (directory / "README.md").write_text("SQL以外は無視する", encoding="utf-8")
    return directory


def _tables(database: SqliteDatabase) -> set[str]:
    with database.transaction() as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {row["name"] for row in rows}


def _applied(database: SqliteDatabase) -> list[tuple[int, str, str]]:
    with database.transaction() as conn:
        rows = conn.execute("SELECT version, name, applied_at FROM schema_migrations ORDER BY 1")
        return [tuple(row) for row in rows]


def test_未適用のマイグレーションを番号順に適用し記録する(
    database: SqliteDatabase, migrations: Path
) -> None:
    applied = Migrator(database, migrations).apply(NOW)

    assert [m.version for m in applied] == [1, 2]
    assert {"a", "b", "schema_migrations"} <= _tables(database)
    assert _applied(database) == [
        (1, "create_a", NOW.isoformat()),
        (2, "create_b", NOW.isoformat()),
    ]


def test_新しいDBでは全件が未適用になる(database: SqliteDatabase, migrations: Path) -> None:
    pending = Migrator(database, migrations).pending()

    assert [(m.version, m.name) for m in pending] == [(1, "create_a"), (2, "create_b")]


def test_適用済みのマイグレーションは再適用しない(
    database: SqliteDatabase, migrations: Path
) -> None:
    migrator = Migrator(database, migrations)
    migrator.apply(NOW)

    assert migrator.pending() == []
    assert migrator.apply(NOW) == []


def test_追加されたマイグレーションだけを適用する(
    database: SqliteDatabase, migrations: Path
) -> None:
    Migrator(database, migrations).apply(NOW)
    (migrations / "0003_create_c.sql").write_text("CREATE TABLE c (id INTEGER);", "utf-8")

    applied = Migrator(database, migrations).apply(NOW)

    assert [m.version for m in applied] == [3]


def test_失敗したマイグレーションは取り消され記録されない(
    database: SqliteDatabase, migrations: Path
) -> None:
    (migrations / "0003_broken.sql").write_text(
        "CREATE TABLE c (id INTEGER);\nTHIS IS NOT SQL;", encoding="utf-8"
    )

    with pytest.raises(MigrationError, match="0003_broken.sql"):
        Migrator(database, migrations).apply(NOW)

    assert "c" not in _tables(database)
    assert [row[0] for row in _applied(database)] == [1, 2]


@pytest.mark.parametrize("name", ["1_short.sql", "0004-dash.sql", "0004_Upper.sql"])
def test_規則に合わないファイル名はMigrationErrorになる(
    database: SqliteDatabase, migrations: Path, name: str
) -> None:
    (migrations / name).write_text("SELECT 1;", encoding="utf-8")

    with pytest.raises(MigrationError, match="ファイル名"):
        Migrator(database, migrations).pending()


def test_番号が重複するとMigrationErrorになる(database: SqliteDatabase, migrations: Path) -> None:
    (migrations / "0002_other.sql").write_text("SELECT 1;", encoding="utf-8")

    with pytest.raises(MigrationError, match="重複"):
        Migrator(database, migrations).pending()


class TestInitialSchema:
    """同梱のマイグレーション（migrations/0001_initial.sql）."""

    def test_全テーブルができる(self, database: SqliteDatabase) -> None:
        Migrator(database).apply(NOW)

        assert _tables(database) >= {
            "works",
            "versions",
            "research_snapshots",
            "sources",
            "claims",
            "reviews",
            "image_assets",
            "version_assets",
            "generation_jobs",
            "usage_records",
            "schema_migrations",
        }

    def test_作品を削除すると作品集約の行が連鎖して消え素材の行は残る(
        self, database: SqliteDatabase
    ) -> None:
        Migrator(database).apply(NOW)
        with closing(database.connect()) as conn:
            conn.executescript(_ONE_WORK_SQL)
            conn.execute("DELETE FROM works WHERE id = 'w'")

            counts = {
                table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in (
                    "versions",
                    "research_snapshots",
                    "sources",
                    "claims",
                    "reviews",
                    "version_assets",
                    "image_assets",
                )
            }

        assert counts == {
            "versions": 0,
            "research_snapshots": 0,
            "sources": 0,
            "claims": 0,
            "reviews": 0,
            "version_assets": 0,
            "image_assets": 1,
        }


_ONE_WORK_SQL = """
INSERT INTO works (id, event_query, medium, created_at) VALUES ('w', 'q', 'kawaraban', 't');
INSERT INTO versions (id, work_id, number, parent_number, origin_kind, changed_elements,
    instruction, title, headline, body, publisher, issue_date_text, issue_year, issue_month,
    issue_day, issue_precision, settings, saved_at)
    VALUES ('v', 'w', 1, NULL, 'initial', '[]', NULL, 't', 'h', 'b', 'p', 'd', 1853, 7, 8,
    'day', '{}', 't');
INSERT INTO research_snapshots (version_id, official_name, location, summary, background,
    reporting_year, reporting_month, reporting_day, reporting_precision, reporting_place,
    selection_reason, uncertainties, later_developments, wareki_hint)
    VALUES ('v', 'n', 'l', 's', 'b', 1853, 7, 8, 'day', 'p', 'r', '[]', '[]', NULL);
INSERT INTO sources (version_id, position, source_id, title, origin, url, retrieved_at, excerpt)
    VALUES ('v', 0, 's', 't', 'o', NULL, 't', 'e');
INSERT INTO claims (version_id, position, text, kind, target, source_ids, note)
    VALUES ('v', 0, 't', 'fiction', 'title', '[]', '');
INSERT INTO reviews (version_id, mandatory, scores, findings, reviewed_at)
    VALUES ('v', '{}', '{}', '[]', 't');
INSERT INTO image_assets (id, kind, origin, width, height, sha256, prompt)
    VALUES ('a', 'thumbnail', 'rendered', 1, 1, 'x', NULL);
INSERT INTO version_assets (version_id, role, asset_id) VALUES ('v', 'thumbnail', 'a');
"""


def test_文字列中のセミコロンと末尾のコメントと最後のセミコロンなしを扱える(
    database: SqliteDatabase, tmp_path: Path
) -> None:
    directory = tmp_path / "edge"
    directory.mkdir()
    (directory / "0001_edge.sql").write_text(
        "CREATE TABLE t (v TEXT);\nINSERT INTO t VALUES ('a;\nb');\nINSERT INTO t VALUES ('c')\n"
        "-- 末尾のコメント\n",
        encoding="utf-8",
    )

    Migrator(database, directory).apply(NOW)

    with database.transaction() as conn:
        assert [row[0] for row in conn.execute("SELECT v FROM t ORDER BY v")] == ["a;\nb", "c"]
