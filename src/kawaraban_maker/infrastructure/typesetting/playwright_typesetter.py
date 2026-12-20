"""Playwright による組版（固定テンプレート → 完成画像 PNG）."""

import io
import logging
from collections.abc import Callable, Mapping
from pathlib import Path
from uuid import UUID

from PIL import Image, UnidentifiedImageError
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page, Route

from kawaraban_maker.application.ports.typesetter import (
    TypesetRequest,
    TypesetResult,
    Typesetter,
    TypesettingError,
)
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.layout_report import LayoutReport
from kawaraban_maker.domain.repositories.asset_store import AssetStore
from kawaraban_maker.domain.services.font_scale_policy import (
    FontScaleAction,
    FontScaleDecision,
    FontScalePolicy,
)
from kawaraban_maker.infrastructure.typesetting.browser_pool import BrowserPool
from kawaraban_maker.infrastructure.typesetting.default_backgrounds import (
    generate_default_background,
)
from kawaraban_maker.infrastructure.typesetting.layout_probe import (
    LAYOUT_PROBE_SCRIPT,
    to_layout_report,
)
from kawaraban_maker.infrastructure.typesetting.page_router import PAGE_URL, resolve
from kawaraban_maker.infrastructure.typesetting.template_renderer import TemplateRenderer
from kawaraban_maker.infrastructure.typesetting.thumbnail import make_thumbnail

logger = logging.getLogger(__name__)

_BACKGROUNDS_DIR = Path(__file__).parent / "templates" / "backgrounds"
# 同梱フォントの FontFace が実際に読み込まれたか（document.fonts.check は代替フォントでも真になる）
# 優先するフォント（青柳疎石）だけで文字が足りると同梱フォントは使われず読み込まれないため、
# 先に読み込ませる（読み込みの失敗は下の判定で false になる）
FONT_LOADED_SCRIPT = """() =>
  document.fonts.load('16px "Noto Serif JP"', "あ")
    .catch(() => undefined)
    .then(() => document.fonts.ready)
    .then(() =>
      [...document.fonts].some(
        (face) => face.family.replace(/["']/g, "") === "Noto Serif JP" && face.status === "loaded"
      )
    )"""
# 倍率は 1.0 から 0.05 刻みで 0.8 まで下がるので、描画は高々5回で終わる. 念のための上限
_MAX_RENDERS = 10


async def serve_locally(
    page: Page, html: str | Callable[[], str], assets: Mapping[UUID, bytes]
) -> None:
    """ページのすべてのリクエストをローカル応答にし、それ以外は遮断する（NFR-23）.

    html に関数を渡すと、リクエストのたびにその時点のHTMLを返す（描き直しで登録し直さない）。
    """
    current_html = html if callable(html) else lambda: html

    async def handle(route: Route) -> None:
        response = resolve(route.request.url, current_html(), assets)
        if response is None:
            logger.warning("組版中の外部リクエストを遮断しました: %s", route.request.url)
            await route.abort("blockedbyclient")
            return
        await route.fulfill(status=200, content_type=response.content_type, body=response.body)

    await page.route("**/*", handle)


def ensure_resolution(png: bytes, width: int, height: int) -> None:
    """完成画像の解像度が設定どおりか確かめる（QA-04）. 違えば TypesettingError."""
    try:
        with Image.open(io.BytesIO(png)) as image:
            size = image.size
    except (UnidentifiedImageError, OSError) as error:
        raise TypesettingError("完成画像を読み取れません") from error
    if size != (width, height):
        raise TypesettingError(
            f"完成画像の解像度 {size[0]}x{size[1]} が設定 {width}x{height} と一致しません"
        )


class PlaywrightTypesetter(Typesetter):
    """固定テンプレートを Chromium 系ブラウザで描画し、はみ出しを見ながら文字サイズを調整する."""

    def __init__(
        self,
        browser_pool: BrowserPool,
        asset_store: AssetStore,
        width: int,
        height: int,
        policy: FontScalePolicy | None = None,
    ) -> None:
        self._browser_pool = browser_pool
        self._asset_store = asset_store
        self._width = width
        self._height = height
        self._policy = policy or FontScalePolicy()
        self._renderer = TemplateRenderer(width, height)

    async def typeset(self, request: TypesetRequest) -> TypesetResult:
        assets = self._read_assets(request)
        scales = self._policy.initial_scales(request.medium)
        html = [""]
        try:
            async with self._browser_pool.new_page(self._width, self._height) as page:
                await serve_locally(page, lambda: html[0], assets)
                for _ in range(_MAX_RENDERS):
                    html[0] = self._renderer.render(request, scales)
                    report = await self._render(page, scales)
                    decision = self._policy.decide(report)
                    if decision.action is not FontScaleAction.RESCALE:
                        png = await page.screenshot(type="png", full_page=False)
                        return self._result(png, report, decision)
                    scales = dict(decision.scales)
        except PlaywrightError as error:
            raise TypesettingError(f"組版の描画に失敗しました: {error}") from error
        raise TypesettingError("文字サイズの調整が終わりませんでした")

    def default_background(self, medium: Medium) -> bytes:
        # 同梱の画像は既定の紙面サイズで作ってある. 設定でサイズを変えたときは同じ手順で作り直す
        bundled = (_BACKGROUNDS_DIR / f"{medium.value}.png").read_bytes()
        with Image.open(io.BytesIO(bundled)) as image:
            if image.size == (self._width, self._height):
                return bundled
        return generate_default_background(medium, self._width, self._height)

    def _read_assets(self, request: TypesetRequest) -> dict[UUID, bytes]:
        # 素材がなければ AssetNotFoundError をそのまま送出する
        images = [request.background, request.illustration]
        return {
            image.asset_id: self._asset_store.read(image.asset_id)
            for image in images
            if image is not None
        }

    async def _render(self, page: Page, scales: Mapping[ElementKind, float]) -> LayoutReport:
        await page.goto(PAGE_URL, wait_until="load")
        if not await page.evaluate(FONT_LOADED_SCRIPT):
            raise TypesettingError("同梱フォントを読み込めませんでした")
        return to_layout_report(await page.evaluate(LAYOUT_PROBE_SCRIPT), scales)

    def _result(
        self, png: bytes, report: LayoutReport, decision: FontScaleDecision
    ) -> TypesetResult:
        ensure_resolution(png, self._width, self._height)
        if not report.matches_size(self._width, self._height):
            raise TypesettingError("紙面の大きさが設定と一致しません")
        return TypesetResult(
            composite_png=png,
            thumbnail_png=make_thumbnail(png),
            report=report,
            decision=decision,
        )
