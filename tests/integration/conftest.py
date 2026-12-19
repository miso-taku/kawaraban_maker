"""統合テストの共通フィクスチャ."""

from collections.abc import AsyncIterator

import pytest

from kawaraban_maker.application.ports.typesetter import TypesettingError
from kawaraban_maker.infrastructure.typesetting.browser_pool import BrowserPool


@pytest.fixture
async def browser_pool() -> AsyncIterator[BrowserPool]:
    """起動したブラウザ. 使えるブラウザがなければテストをスキップする."""
    pool = BrowserPool()
    try:
        await pool.start()
    except TypesettingError as error:
        pytest.skip(f"組版に使えるブラウザがありません: {error}")
    try:
        yield pool
    finally:
        await pool.stop()
