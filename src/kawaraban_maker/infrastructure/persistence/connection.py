"""SQLite接続の生成とトランザクション（architecture.md 6.4節）."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

BUSY_TIMEOUT_MS = 5000


class SqliteDatabase:
    """SQLiteのDBファイル. 操作ごとに接続を開き、スレッドをまたいで共有しない."""

    def __init__(self, path: Path) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    def connect(self) -> sqlite3.Connection:
        """設定済みの接続を開く（自動コミットモード。トランザクションは呼び出し側が BEGIN する）.

        呼び出し側で必ず閉じること。通常は transaction() を使う。
        """
        self._path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def transaction(self, write: bool = False) -> Iterator[sqlite3.Connection]:
        """1トランザクションの接続を渡す. 正常終了でコミット、例外でロールバックして閉じる.

        Args:
            write: True なら開始時に書き込みロックを取る（BEGIN IMMEDIATE）。読んでから書く
                処理で、途中のロック昇格が busy_timeout を待たずに失敗するのを防ぐ。
        """
        with closing(self.connect()) as conn:
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")
