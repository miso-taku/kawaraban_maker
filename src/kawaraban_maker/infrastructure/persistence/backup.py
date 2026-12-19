"""DBのオンラインバックアップと世代管理（architecture.md 6.5節）."""

import os
import re
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

DEFAULT_KEEP = 7
DEFAULT_INTERVAL = timedelta(hours=24)
_FILE_NAME = re.compile(r"kawaraban-(\d{8}-\d{6})\.sqlite3")
_TIME_FORMAT = "%Y%m%d-%H%M%S"


class BackupManager:
    """`kawaraban-YYYYMMDD-HHMMSS.sqlite3`（UTC）として複製し、最新の世代だけを残す.

    世代の新旧はファイル名の日時で決め、規則に合わないファイルには触れない。
    """

    def __init__(self, database_path: Path, backup_dir: Path, keep: int = DEFAULT_KEEP) -> None:
        if keep < 1:
            raise ValueError("保持するバックアップの世代数は1以上で指定してください")
        self._database_path = database_path
        self._backup_dir = backup_dir
        self._keep = keep

    def backup(self, now: datetime) -> Path | None:
        """DBを複製し、古い世代を削除する. DBファイルがなければ何もせず None.

        同じ秒のバックアップが既にあれば上書きする。
        """
        if not self._database_path.exists():
            return None
        self._backup_dir.mkdir(parents=True, exist_ok=True)
        target = (
            self._backup_dir / f"kawaraban-{now.astimezone(UTC).strftime(_TIME_FORMAT)}.sqlite3"
        )
        # 書きかけのファイルを世代に数えないよう、一時ファイルに複製してから置き換える
        temp = target.with_name(f".tmp-{target.name}")
        try:
            temp.unlink(missing_ok=True)
            _copy_database(self._database_path, temp)
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
        self._prune(keep_path=target)
        return target

    def backup_if_due(self, now: datetime, interval: timedelta = DEFAULT_INTERVAL) -> Path | None:
        """前回から interval 以上たっていれば（またはまだなければ）バックアップする."""
        latest = self.latest_backup_time()
        if latest is not None and now - latest < interval:
            return None
        return self.backup(now)

    def latest_backup_time(self) -> datetime | None:
        """最新のバックアップの日時（UTC）. なければ None."""
        backups = self._backups()
        return backups[-1][0] if backups else None

    def _backups(self) -> list[tuple[datetime, Path]]:
        if not self._backup_dir.exists():
            return []
        found = []
        for path in self._backup_dir.iterdir():
            match = _FILE_NAME.fullmatch(path.name)
            if match is not None:
                taken = datetime.strptime(match.group(1), _TIME_FORMAT).replace(tzinfo=UTC)
                found.append((taken, path))
        return sorted(found)

    def _prune(self, keep_path: Path) -> None:
        """古い世代から削除する. 時計が戻った場合でも、作ったばかりの keep_path は残す."""
        backups = [entry for entry in self._backups() if entry[1] != keep_path]
        for _, path in backups[: max(len(backups) + 1 - self._keep, 0)]:
            path.unlink()


def _copy_database(source: Path, destination: Path) -> None:
    """オンラインバックアップAPIでDBを複製する."""
    with (
        closing(sqlite3.connect(source)) as source_conn,
        closing(sqlite3.connect(destination)) as destination_conn,
    ):
        source_conn.backup(destination_conn)
