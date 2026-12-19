"""テスト全体で共有するフィクスチャ."""

import logging
from collections.abc import Iterator

import pytest

_WATCHED_LOGGERS = ("", "uvicorn", "uvicorn.error", "uvicorn.access")


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    """テストで変更したログ設定（ハンドラー・レベル・伝播）を元に戻す.

    configure_logging はルートロガー等を変更するため、他のテストへの影響と、
    Windows でログファイルが開いたまま tmp_path を削除できない問題を防ぐ。
    """
    loggers = [logging.getLogger(name) for name in _WATCHED_LOGGERS]
    before = [(list(lg.handlers), lg.level, lg.propagate) for lg in loggers]
    yield
    for logger, (handlers, level, propagate) in zip(loggers, before, strict=True):
        for handler in list(logger.handlers):
            if handler not in handlers:
                logger.removeHandler(handler)
                handler.close()
        for handler in handlers:
            if handler not in logger.handlers:
                logger.addHandler(handler)
        logger.setLevel(level)
        logger.propagate = propagate
