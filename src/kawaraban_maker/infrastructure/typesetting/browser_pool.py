"""組版に使うブラウザ（Playwright）の起動・終了・ページ生成."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager

from playwright.async_api import Browser, BrowserType, Page, Playwright, async_playwright
from playwright.async_api import Error as PlaywrightError

from kawaraban_maker.application.ports.typesetter import TypesettingError

logger = logging.getLogger(__name__)

Launcher = Callable[[BrowserType], Awaitable[Browser]]


async def _bundled_chromium(browser_type: BrowserType) -> Browser:
    return await browser_type.launch()


async def _edge(browser_type: BrowserType) -> Browser:
    return await browser_type.launch(channel="msedge")


async def _chrome(browser_type: BrowserType) -> Browser:
    return await browser_type.launch(channel="chrome")


# 同梱 Chromium → Edge → Chrome の順に試す
DEFAULT_LAUNCHERS: tuple[Launcher, ...] = (_bundled_chromium, _edge, _chrome)


class BrowserPool:
    """1つのブラウザを起動しておき、描画ごとに新しいコンテキストのページを渡す."""

    def __init__(self, launchers: Sequence[Launcher] = DEFAULT_LAUNCHERS) -> None:
        self._launchers = tuple(launchers)
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        """ブラウザを起動する. どれも起動できなければ TypesettingError."""
        async with self._lock:
            if self._browser is not None:
                return
            playwright = await async_playwright().start()
            try:
                await self._launch(playwright)
            except BaseException:
                await playwright.stop()
                raise
            self._playwright = playwright

    async def _launch(self, playwright: Playwright) -> None:
        errors: list[str] = []
        for launch in self._launchers:
            try:
                self._browser = await launch(playwright.chromium)
            except PlaywrightError as error:
                errors.append(str(error).splitlines()[0] if str(error) else repr(error))
                continue
            logger.info("組版用のブラウザを起動しました: %s", self._browser.version)
            return
        raise TypesettingError(
            "組版用のブラウザを起動できません。"
            "`uv run playwright install chromium` でブラウザを用意してください"
            f"（{' / '.join(errors)}）"
        )

    async def stop(self) -> None:
        """ブラウザを閉じる. 起動していなければ何もしない."""
        browser, playwright = self._browser, self._playwright
        self._browser = None
        self._playwright = None
        if browser is not None:
            await browser.close()
        if playwright is not None:
            await playwright.stop()

    @asynccontextmanager
    async def new_page(self, width: int, height: int) -> AsyncIterator[Page]:
        """ビューポートが width × height（等倍）のページ. 抜けるとコンテキストごと閉じる."""
        if self._browser is None:
            raise TypesettingError("組版用のブラウザが起動していません")
        context = await self._browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=1,
            service_workers="block",
        )
        try:
            yield await context.new_page()
        finally:
            await context.close()
