"""SQLiteによる作品一覧の読み取りモデル."""

import sqlite3
from uuid import UUID

from kawaraban_maker.application.ports.work_query_service import (
    DEFAULT_LIMIT,
    WorkQueryService,
    WorkSummary,
)
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.infrastructure.persistence import codecs
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase

# 各作品の最新バージョン（番号が最大）と、その正式名称・サムネイルを結合する
_SELECT = """
SELECT w.id, w.event_query, w.medium, w.created_at, v.number, v.issue_date_text,
       r.official_name, va.asset_id AS thumbnail_asset_id
FROM works w
JOIN versions v
  ON v.work_id = w.id
 AND v.number = (SELECT MAX(number) FROM versions WHERE work_id = w.id)
JOIN research_snapshots r ON r.version_id = v.id
JOIN version_assets va ON va.version_id = v.id AND va.role = 'thumbnail'
"""


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _to_summary(row: sqlite3.Row) -> WorkSummary:
    return WorkSummary(
        work_id=UUID(row["id"]),
        event_query=row["event_query"],
        official_name=row["official_name"],
        medium=Medium(row["medium"]),
        issue_date_text=row["issue_date_text"],
        latest_version_number=row["number"],
        thumbnail_asset_id=UUID(row["thumbnail_asset_id"]),
        created_at=codecs.decode_datetime(row["created_at"]),
    )


class SqliteWorkQueryService(WorkQueryService):
    def __init__(self, database: SqliteDatabase) -> None:
        self._database = database

    def list_summaries(
        self,
        keyword: str | None = None,
        medium: Medium | None = None,
        newest_first: bool = True,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
    ) -> list[WorkSummary]:
        if limit < 1 or offset < 0:
            raise ValueError("limit は1以上、offset は0以上で指定してください")
        conditions: list[str] = []
        params: list[object] = []
        if medium is not None:
            conditions.append("w.medium = ?")
            params.append(medium.value)
        if keyword is not None and keyword.strip():
            pattern = f"%{_escape_like(keyword.strip())}%"
            conditions.append(
                "(w.event_query LIKE ? ESCAPE '\\' OR r.official_name LIKE ? ESCAPE '\\')"
            )
            params.extend([pattern, pattern])
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        direction = "DESC" if newest_first else "ASC"
        order = f"ORDER BY w.created_at {direction}, w.id {direction}"
        sql = f"{_SELECT} {where} {order} LIMIT ? OFFSET ?"
        with self._database.transaction() as conn:
            rows = conn.execute(sql, [*params, limit, offset]).fetchall()
        return [_to_summary(row) for row in rows]
