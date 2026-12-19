"""PlaywrightTypesetter のユニットテスト（Fake のページで描画ループを確かめる）."""

import io
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

import pytest
from PIL import Image
from playwright.async_api import Error as PlaywrightError

from kawaraban_maker.application.ports.typesetter import TypesetRequest, TypesettingError
from kawaraban_maker.domain.exceptions import AssetNotFoundError
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.models.work.layout_report import LayoutReport
from kawaraban_maker.domain.services.font_scale_policy import (
    FontScaleAction,
    FontScaleDecision,
    FontScalePolicy,
)
from kawaraban_maker.infrastructure.typesetting.layout_probe import LAYOUT_PROBE_SCRIPT
from kawaraban_maker.infrastructure.typesetting.page_router import PAGE_URL
from kawaraban_maker.infrastructure.typesetting.playwright_typesetter import (
    FONT_LOADED_SCRIPT,
    PlaywrightTypesetter,
    ensure_resolution,
)
from tests.fakes.builders import an_article, an_asset
from tests.fakes.in_memory_asset_store import InMemoryAssetStore

WIDTH, HEIGHT = 300, 400


def _png(width: int, height: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (240, 230, 210)).save(buffer, format="PNG")
    return buffer.getvalue()


def _size(png: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(png)) as image:
        return image.size


def _probe(overflowing: tuple[str, ...] = (), width: int = WIDTH) -> dict[str, Any]:
    return {"overflowing": list(overflowing), "overlapping": [], "width": width, "height": HEIGHT}


@dataclass
class FakeRequest:
    url: str


@dataclass
class FakeRoute:
    request: FakeRequest
    fulfilled: dict[str, Any] | None = None
    aborted: bool = False

    async def fulfill(self, **kwargs: Any) -> None:
        self.fulfilled = kwargs

    async def abort(self, error_code: str | None = None) -> None:
        self.aborted = True


@dataclass
class FakePage:
    """描画のたびに計測結果を1つずつ返すページ."""

    probes: list[dict[str, Any]]
    screenshot_png: bytes = field(default_factory=lambda: _png(WIDTH, HEIGHT))
    font_loaded: bool = True
    goto_error: Exception | None = None
    handlers: list[Callable[[Any], Any]] = field(default_factory=list)
    renders: int = 0

    async def route(self, pattern: str, handler: Callable[[Any], Any]) -> None:
        self.handlers.append(handler)

    async def goto(self, url: str, **kwargs: Any) -> None:
        if self.goto_error is not None:
            raise self.goto_error
        assert url == PAGE_URL
        self.renders += 1

    async def evaluate(self, script: str, arg: Any = None) -> Any:
        if script == LAYOUT_PROBE_SCRIPT:
            return self.probes[min(self.renders, len(self.probes)) - 1]
        if script == FONT_LOADED_SCRIPT:
            return self.font_loaded
        return True

    async def screenshot(self, **kwargs: Any) -> bytes:
        return self.screenshot_png


class FakeBrowserPool:
    def __init__(self, page: FakePage) -> None:
        self.page = page
        self.sizes: list[tuple[int, int]] = []

    @asynccontextmanager
    async def new_page(self, width: int, height: int) -> AsyncIterator[FakePage]:
        self.sizes.append((width, height))
        yield self.page


class AlwaysRescale(FontScalePolicy):
    def decide(self, report: LayoutReport) -> FontScaleDecision:
        return FontScaleDecision(FontScaleAction.RESCALE, report.applied_font_scale)


@pytest.fixture
def store() -> InMemoryAssetStore:
    return InMemoryAssetStore()


def _request(store: InMemoryAssetStore, medium: Medium = Medium.TATEFUDA) -> TypesetRequest:
    background = store.put(_png(10, 10), AssetKind.BACKGROUND, AssetOrigin.TEMPLATE_DEFAULT)
    illustration = (
        store.put(_png(10, 10), AssetKind.ILLUSTRATION, AssetOrigin.AI_GENERATED)
        if medium is Medium.KAWARABAN
        else None
    )
    return TypesetRequest(
        an_article(medium), Publisher("江戸瓦版屋"), "嘉永六年六月三日", background, illustration
    )


def _typesetter(
    page: FakePage, store: InMemoryAssetStore, policy: FontScalePolicy | None = None
) -> tuple[PlaywrightTypesetter, FakeBrowserPool]:
    pool = FakeBrowserPool(page)
    return PlaywrightTypesetter(pool, store, WIDTH, HEIGHT, policy), pool  # type: ignore[arg-type]


class Test描画ループ:
    async def test_収まれば1回の描画で受け入れる(self, store: InMemoryAssetStore) -> None:
        page = FakePage([_probe()])
        typesetter, pool = _typesetter(page, store)

        result = await typesetter.typeset(_request(store))

        assert result.decision.action is FontScaleAction.ACCEPT
        assert page.renders == 1
        assert pool.sizes == [(WIDTH, HEIGHT)]
        assert result.composite_png == page.screenshot_png
        assert _size(result.thumbnail_png) == (384, 512)

    async def test_はみ出した要素の倍率を下げて描き直す(self, store: InMemoryAssetStore) -> None:
        page = FakePage([_probe(("body",)), _probe()])
        typesetter, _ = _typesetter(page, store)

        result = await typesetter.typeset(_request(store))

        assert page.renders == 2
        assert result.decision.action is FontScaleAction.ACCEPT
        assert result.report.applied_font_scale[ElementKind.BODY] == 0.95
        assert result.report.applied_font_scale[ElementKind.TITLE] == 1.0

    async def test_下限でも収まらなければ短縮を求める(self, store: InMemoryAssetStore) -> None:
        page = FakePage([_probe(("body",))])
        typesetter, _ = _typesetter(page, store)

        result = await typesetter.typeset(_request(store))

        assert page.renders == 5  # 1.0, 0.95, 0.9, 0.85, 0.8
        assert result.decision.action is FontScaleAction.SHORTEN
        assert result.decision.elements_to_shorten == {ElementKind.BODY}

    async def test_調整が終わらなければエラー(self, store: InMemoryAssetStore) -> None:
        typesetter, _ = _typesetter(FakePage([_probe(("body",))]), store, AlwaysRescale())

        with pytest.raises(TypesettingError, match="終わりません"):
            await typesetter.typeset(_request(store))

    async def test_ルートは1ページに1回だけ登録し最後のHTMLを返す(
        self, store: InMemoryAssetStore
    ) -> None:
        page = FakePage([_probe(("body",)), _probe()])
        typesetter, _ = _typesetter(page, store)

        await typesetter.typeset(_request(store))

        assert len(page.handlers) == 1
        route = FakeRoute(FakeRequest(PAGE_URL))
        await page.handlers[0](route)
        assert route.fulfilled is not None
        assert b"--scale: 0.95" in route.fulfilled["body"]

    async def test_ページ外へのリクエストは遮断する(self, store: InMemoryAssetStore) -> None:
        page = FakePage([_probe()])
        typesetter, _ = _typesetter(page, store)
        await typesetter.typeset(_request(store))

        route = FakeRoute(FakeRequest("https://example.com/"))
        await page.handlers[0](route)

        assert route.aborted
        assert route.fulfilled is None


class Test描画の失敗:
    async def test_素材がなければ素材なしのエラー(self, store: InMemoryAssetStore) -> None:
        typesetter, pool = _typesetter(FakePage([_probe()]), store)
        request = _request(store)
        request = TypesetRequest(
            request.article,
            request.publisher,
            request.issue_date_text,
            an_asset(AssetKind.BACKGROUND),
            None,
        )

        with pytest.raises(AssetNotFoundError):
            await typesetter.typeset(request)
        assert pool.sizes == []  # ブラウザを使う前に失敗する

    async def test_同梱フォントを読み込めなければエラー(self, store: InMemoryAssetStore) -> None:
        typesetter, _ = _typesetter(FakePage([_probe()], font_loaded=False), store)

        with pytest.raises(TypesettingError, match="フォント"):
            await typesetter.typeset(_request(store))

    async def test_ブラウザのエラーは組版エラーにする(self, store: InMemoryAssetStore) -> None:
        page = FakePage([_probe()], goto_error=PlaywrightError("crashed"))
        typesetter, _ = _typesetter(page, store)

        with pytest.raises(TypesettingError, match="描画"):
            await typesetter.typeset(_request(store))

    async def test_紙面の大きさが設定と違えばエラー(self, store: InMemoryAssetStore) -> None:
        typesetter, _ = _typesetter(FakePage([_probe(width=WIDTH + 1)]), store)

        with pytest.raises(TypesettingError, match="紙面"):
            await typesetter.typeset(_request(store))

    async def test_完成画像の解像度が設定と違えばエラー(self, store: InMemoryAssetStore) -> None:
        page = FakePage([_probe()], screenshot_png=_png(WIDTH, HEIGHT + 1))
        typesetter, _ = _typesetter(page, store)

        with pytest.raises(TypesettingError, match="解像度"):
            await typesetter.typeset(_request(store))


class Test解像度の検査:
    def test_一致すれば通る(self) -> None:
        ensure_resolution(_png(WIDTH, HEIGHT), WIDTH, HEIGHT)

    def test_違えばエラー(self) -> None:
        with pytest.raises(TypesettingError, match="解像度"):
            ensure_resolution(_png(100, 100), WIDTH, HEIGHT)

    def test_画像でなければエラー(self) -> None:
        with pytest.raises(TypesettingError, match="読み取れません"):
            ensure_resolution(b"not png", WIDTH, HEIGHT)


class Test既定の背景:
    @pytest.mark.parametrize("medium", list(Medium))
    def test_設定のサイズで返す(self, store: InMemoryAssetStore, medium: Medium) -> None:
        typesetter = PlaywrightTypesetter(FakeBrowserPool(FakePage([])), store, 320, 240)  # type: ignore[arg-type]

        assert _size(typesetter.default_background(medium)) == (320, 240)

    @pytest.mark.parametrize("medium", list(Medium))
    def test_同梱のサイズなら同梱の画像を返す(
        self, store: InMemoryAssetStore, medium: Medium
    ) -> None:
        typesetter = PlaywrightTypesetter(FakeBrowserPool(FakePage([])), store, 1536, 2048)  # type: ignore[arg-type]
        bundled = (
            "src/kawaraban_maker/infrastructure/typesetting/templates/backgrounds/"
            f"{medium.value}.png"
        )

        with open(bundled, "rb") as file:
            assert typesetter.default_background(medium) == file.read()
