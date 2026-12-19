"""BrowserPool のテスト."""

import asyncio

import pytest
from playwright.async_api import BrowserType
from playwright.async_api import Error as PlaywrightError

from kawaraban_maker.application.ports.typesetter import TypesettingError
from kawaraban_maker.infrastructure.typesetting.browser_pool import BrowserPool

pytestmark = pytest.mark.typesetting


async def test_page_has_requested_viewport(browser_pool: BrowserPool) -> None:
    async with browser_pool.new_page(320, 480) as page:
        size = await page.evaluate("() => [window.innerWidth, window.innerHeight]")
        ratio = await page.evaluate("() => window.devicePixelRatio")

    assert size == [320, 480]
    assert ratio == 1


async def test_cannot_open_page_after_stop() -> None:
    pool = BrowserPool()
    try:
        await pool.start()
    except TypesettingError as error:
        pytest.skip(f"組版に使えるブラウザがありません: {error}")
    await pool.stop()

    with pytest.raises(TypesettingError, match="起動"):
        async with pool.new_page(10, 10):
            pass


async def test_cannot_open_page_before_start() -> None:
    with pytest.raises(TypesettingError, match="起動"):
        async with BrowserPool().new_page(10, 10):
            pass


async def test_stop_without_start_is_noop() -> None:
    await BrowserPool().stop()


async def test_error_when_no_browser_can_be_launched() -> None:
    attempts: list[str] = []

    def failing(label: str):  # type: ignore[no-untyped-def]
        async def launch(browser_type: BrowserType):  # type: ignore[no-untyped-def]
            attempts.append(label)
            raise PlaywrightError(f"{label} is missing")

        return launch

    pool = BrowserPool(launchers=(failing("chromium"), failing("msedge")))

    with pytest.raises(TypesettingError, match="playwright install chromium"):
        await pool.start()
    assert attempts == ["chromium", "msedge"]
    await pool.stop()


async def test_falls_back_to_next_launcher() -> None:
    async def failing(browser_type: BrowserType):  # type: ignore[no-untyped-def]
        raise PlaywrightError("missing")

    async def default(browser_type: BrowserType):  # type: ignore[no-untyped-def]
        return await browser_type.launch(channel="msedge")

    pool = BrowserPool(launchers=(failing, default))
    try:
        await pool.start()
    except TypesettingError as error:
        pytest.skip(f"Edge がありません: {error}")
    try:
        async with pool.new_page(10, 10) as page:
            assert await page.evaluate("() => 1 + 1") == 2
    finally:
        await pool.stop()


async def test_想定外の起動エラーはそのまま送出し再び起動できる() -> None:
    async def broken(browser_type: BrowserType):  # type: ignore[no-untyped-def]
        raise OSError("disk error")

    pool = BrowserPool(launchers=(broken,))

    with pytest.raises(OSError, match="disk error"):
        await pool.start()
    await pool.stop()


async def test_同時に起動してもブラウザは1つ() -> None:
    launches = 0

    async def counting(browser_type: BrowserType):  # type: ignore[no-untyped-def]
        nonlocal launches
        launches += 1
        await asyncio.sleep(0.05)
        return await browser_type.launch(channel="msedge")

    pool = BrowserPool(launchers=(counting,))
    try:
        await asyncio.gather(pool.start(), pool.start())
    except TypesettingError as error:
        pytest.skip(f"Edge がありません: {error}")
    finally:
        await pool.stop()

    assert launches == 1
