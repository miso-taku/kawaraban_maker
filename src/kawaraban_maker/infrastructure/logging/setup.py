"""ログ設定とAPIキーの伏せ字.

ログはルートロガーのハンドラー（ファイル・コンソール）で出力する。伏せ字はフォーマッターで
最終的な文字列（メッセージ・引数・トレースバック）に適用するため、子ロガーから伝播した
レコードや logger.exception のトレースバックにも効く。
"""

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FILE_NAME = "app.log"
MAX_LOG_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 5
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"

_SECRET_PATTERN = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")
_MASK = "sk-***"
_MARKER = "_kawaraban_handler"
# uvicorn は自前のハンドラーを持ち、ルートへ伝播しない。伏せ字を効かせるためルートに集約する
_UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")


def mask_secrets(text: str) -> str:
    """文字列中のAPIキー形式（sk-...）を伏せ字にする."""
    return _SECRET_PATTERN.sub(_MASK, text)


class SecretMaskingFormatter(logging.Formatter):
    """出力文字列全体からAPIキーを伏せ字にするフォーマッター."""

    def format(self, record: logging.LogRecord) -> str:
        return mask_secrets(super().format(record))


def _mark(handler: logging.Handler) -> logging.Handler:
    setattr(handler, _MARKER, True)
    handler.setFormatter(SecretMaskingFormatter(LOG_FORMAT))
    return handler


def _is_ours(handler: logging.Handler) -> bool:
    return getattr(handler, _MARKER, False) is True


def configure_logging(log_dir: Path, level: int = logging.INFO) -> None:
    """ログをファイル（ローテーション）とコンソールに出力するよう設定する.

    何度呼んでもハンドラーは重複しない。2回目以降の呼び出しでは log_dir は使われない。

    Args:
        log_dir: ログファイルを置くディレクトリ。なければ作成する。
        level: ルートロガーのログレベル。
    """
    root = logging.getLogger()
    root.setLevel(level)
    if not any(_is_ours(handler) for handler in root.handlers):
        log_dir.mkdir(parents=True, exist_ok=True)
        root.addHandler(
            _mark(
                RotatingFileHandler(
                    log_dir / LOG_FILE_NAME,
                    maxBytes=MAX_LOG_BYTES,
                    backupCount=LOG_BACKUP_COUNT,
                    encoding="utf-8",
                )
            )
        )
        root.addHandler(_mark(logging.StreamHandler()))
    for name in _UVICORN_LOGGERS:
        logger = logging.getLogger(name)
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
        logger.propagate = True
