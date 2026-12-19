"""起動時のDB初期化: バックアップとマイグレーション（architecture.md 6.3節・6.5節）."""

from datetime import datetime

from kawaraban_maker.infrastructure.persistence.backup import BackupManager
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.migrator import Migration, Migrator


def initialize_database(
    database: SqliteDatabase, migrator: Migrator, backups: BackupManager, now: datetime
) -> list[Migration]:
    """必要ならバックアップを取り、未適用のマイグレーションを適用する.

    既存のDBに未適用のマイグレーションがあれば必ずバックアップし、なければ前回から
    24時間以上たっている場合だけバックアップする。新しいDBはバックアップしない。

    Returns:
        適用したマイグレーション.

    Raises:
        MigrationError: マイグレーションの適用に失敗した場合.
    """
    existed = database.path.exists()  # pending() が接続してファイルを作る前に確認する
    pending = migrator.pending()
    if existed and pending:
        backups.backup(now)
    elif existed:
        backups.backup_if_due(now)
    return migrator.apply(now)
