"""SQLiteによる作品リポジトリ."""

from uuid import UUID

from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.domain.repositories.work_repository import WorkRepository
from kawaraban_maker.infrastructure.persistence import codecs
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.version_rows import insert_version, load_versions


class SqliteWorkRepository(WorkRepository):
    """作品集約を works・versions と関連テーブルに保存する.

    バージョンは挿入のみで、保存済みのバージョンは更新しない（FR-304）。UPDATE 文は持たない。
    """

    def __init__(self, database: SqliteDatabase) -> None:
        self._database = database

    def find_by_id(self, work_id: UUID) -> Work | None:
        with self._database.transaction() as conn:
            row = conn.execute("SELECT * FROM works WHERE id = ?", (str(work_id),)).fetchone()
            if row is None:
                return None
            versions = load_versions(conn, work_id)
        return Work.reconstruct(
            work_id,
            EventQuery(row["event_query"]),
            Medium(row["medium"]),
            codecs.decode_datetime(row["created_at"]),
            versions,
        )

    def save(self, work: Work) -> None:
        with self._database.transaction(write=True) as conn:
            conn.execute(
                "INSERT OR IGNORE INTO works (id, event_query, medium, created_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    str(work.id),
                    work.event_query.text,
                    work.medium.value,
                    codecs.encode_datetime(work.created_at),
                ),
            )
            saved = {
                row["id"]
                for row in conn.execute(
                    "SELECT id FROM versions WHERE work_id = ?", (str(work.id),)
                ).fetchall()
            }
            for version in work.versions:
                if str(version.version_id) not in saved:
                    insert_version(conn, work.id, version)

    def delete(self, work_id: UUID) -> None:
        # バージョンと関連行は ON DELETE CASCADE で消える。画像素材は他と共有しうるため残す
        with self._database.transaction(write=True) as conn:
            conn.execute("DELETE FROM works WHERE id = ?", (str(work_id),))
