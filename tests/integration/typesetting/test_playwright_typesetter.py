"""PlaywrightTypesetter のテスト（実際のブラウザで描画する）."""

import io
from dataclasses import replace
from uuid import uuid4

import pytest
from PIL import Image, ImageDraw, ImageStat

from kawaraban_maker.application.ports.typesetter import TypesetRequest
from kawaraban_maker.domain.exceptions import AssetNotFoundError
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.services.font_scale_policy import FontScaleAction, FontScalePolicy
from kawaraban_maker.infrastructure.typesetting.browser_pool import BrowserPool
from kawaraban_maker.infrastructure.typesetting.page_router import PAGE_URL
from kawaraban_maker.infrastructure.typesetting.playwright_typesetter import (
    FONT_LOADED_SCRIPT,
    PlaywrightTypesetter,
    serve_locally,
)
from tests.fakes.builders import an_article, an_asset
from tests.fakes.in_memory_asset_store import InMemoryAssetStore

pytestmark = pytest.mark.typesetting

WIDTH, HEIGHT = 1536, 2048
KAWARABAN_BODY_200 = (
    "嘉永六年六月三日、相州浦賀の沖合に、見慣れぬ黒き大船四艘あらわれ候。"
    "船は煙を吐き、帆を張らずして波を進み、浦賀の者ども大いに驚き騒ぐ。"
    "異国の使い、国書を携えて来たりと申し、奉行所の役人ども急ぎ駆けつけ、"
    "その応対に昼夜を分かたず追われ候。江戸表へは早馬にて知らせ届き、"
    "市中にては異国船見物に出かける者も多く、浦賀への道は人で溢れたる由。"
    "この先いかなる沙汰あるや、皆々固唾を呑みて見守り候。"
)
TATEFUDA_BODY_120 = (
    "此度浦賀沖へ異国船渡来に付き、浦方の者共は猥りに船を寄せ申すまじく候。"
    "見物と称し海辺へ多人数罷り出づる儀、堅く差し止め候。"
    "異国人より物を貰い受け、又は売り渡す儀、一切相成らず。"
    "右の趣、村々の者共へ洩れなく申し聞かすべきもの也。"
)


def _png(width: int, height: int, color: tuple[int, int, int]) -> bytes:
    image = Image.new("RGB", (width, height), color)
    draw = ImageDraw.Draw(image)
    draw.ellipse((width // 4, height // 4, width * 3 // 4, height * 3 // 4), fill=(60, 60, 60))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def store() -> InMemoryAssetStore:
    return InMemoryAssetStore()


@pytest.fixture
def typesetter(browser_pool: BrowserPool, store: InMemoryAssetStore) -> PlaywrightTypesetter:
    return PlaywrightTypesetter(browser_pool, store, WIDTH, HEIGHT)


def _request(
    typesetter: PlaywrightTypesetter,
    store: InMemoryAssetStore,
    medium: Medium,
    body: str | None = None,
    publisher: str = "江戸瓦版屋",
    issue_date_text: str = "嘉永六年六月三日",
) -> TypesetRequest:
    article = an_article(medium)
    if body is not None:
        article = replace(article, body=body)
    background = store.put(
        typesetter.default_background(medium), AssetKind.BACKGROUND, AssetOrigin.TEMPLATE_DEFAULT
    )
    illustration = (
        store.put(
            _png(1024, 1024, (230, 220, 200)), AssetKind.ILLUSTRATION, AssetOrigin.AI_GENERATED
        )
        if medium is Medium.KAWARABAN
        else None
    )
    return TypesetRequest(
        article=article,
        publisher=Publisher(publisher),
        issue_date_text=issue_date_text,
        background=background,
        illustration=illustration,
    )


def _image(png: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(png))
    assert image.format == "PNG"
    return image


async def test_composite_and_thumbnail_sizes(
    typesetter: PlaywrightTypesetter, store: InMemoryAssetStore
) -> None:
    result = await typesetter.typeset(_request(typesetter, store, Medium.KAWARABAN))

    assert _image(result.composite_png).size == (WIDTH, HEIGHT)
    assert _image(result.thumbnail_png).size == (384, 512)
    assert result.report.matches_size(WIDTH, HEIGHT)


@pytest.mark.parametrize(
    ("medium", "body"),
    [(Medium.KAWARABAN, KAWARABAN_BODY_200), (Medium.TATEFUDA, TATEFUDA_BODY_120)],
)
async def test_standard_article_fits(
    typesetter: PlaywrightTypesetter, store: InMemoryAssetStore, medium: Medium, body: str
) -> None:
    result = await typesetter.typeset(_request(typesetter, store, medium, body))

    assert result.decision.action is FontScaleAction.ACCEPT
    assert result.report.is_clean
    assert dict(result.report.applied_font_scale) == FontScalePolicy().initial_scales(medium)


@pytest.mark.parametrize(
    ("medium", "body"),
    [(Medium.KAWARABAN, KAWARABAN_BODY_200), (Medium.TATEFUDA, TATEFUDA_BODY_120)],
)
async def test_longest_publisher_and_issue_date_fit(
    typesetter: PlaywrightTypesetter, store: InMemoryAssetStore, medium: Medium, body: str
) -> None:
    publisher = "江戸日本橋通油町" * 3 + "瓦版屋版元出版"  # 上限の30文字
    request = _request(
        typesetter,
        store,
        medium,
        body,
        publisher=publisher[:30],
        issue_date_text="明治四十五年七月三十日（夕刻）",
    )

    result = await typesetter.typeset(request)

    problems = result.report.problem_elements
    assert ElementKind.PUBLISHER not in problems
    assert ElementKind.ISSUE_DATE not in problems


async def test_too_long_body_scales_down_to_minimum_then_shortens(
    typesetter: PlaywrightTypesetter, store: InMemoryAssetStore
) -> None:
    body = (KAWARABAN_BODY_200 * 3)[:590]

    result = await typesetter.typeset(_request(typesetter, store, Medium.KAWARABAN, body))

    assert result.decision.action is FontScaleAction.SHORTEN
    assert result.decision.elements_to_shorten == {ElementKind.BODY}
    assert result.report.applied_font_scale[ElementKind.BODY] == FontScalePolicy.MIN_SCALE
    assert result.report.applied_font_scale[ElementKind.TITLE] == FontScalePolicy.DEFAULT_SCALE


async def test_japanese_text_is_drawn(
    typesetter: PlaywrightTypesetter, store: InMemoryAssetStore
) -> None:
    request = _request(typesetter, store, Medium.TATEFUDA, TATEFUDA_BODY_120)
    background = _image(store.read(request.background.asset_id)).convert("L")

    result = await typesetter.typeset(request)

    composite = _image(result.composite_png).convert("L")
    # 本文の領域は背景より暗い画素（墨色の文字）が増え、ばらつきも大きくなる
    box = (440, 220, 1340, 1620)
    dark_pixels = sum(composite.crop(box).histogram()[:90])
    assert dark_pixels > 20_000
    assert (
        ImageStat.Stat(composite.crop(box)).stddev[0]
        > ImageStat.Stat(background.resize((WIDTH, HEIGHT)).crop(box)).stddev[0]
    )


async def test_missing_asset_raises(
    typesetter: PlaywrightTypesetter, store: InMemoryAssetStore
) -> None:
    request = _request(typesetter, store, Medium.TATEFUDA)
    request = replace(request, background=an_asset(AssetKind.BACKGROUND))

    with pytest.raises(AssetNotFoundError):
        await typesetter.typeset(request)


async def test_external_requests_are_blocked(browser_pool: BrowserPool) -> None:
    asset_id = uuid4()
    async with browser_pool.new_page(200, 200) as page:
        await serve_locally(page, "<!DOCTYPE html><p>紙面</p>", {asset_id: b"png"})
        await page.goto(PAGE_URL)

        local = await page.evaluate(
            "async (id) => (await fetch(`/assets/${id}`)).status", str(asset_id)
        )
        external = await page.evaluate(
            """async () => {
                try { await fetch("https://example.com/"); return "fetched"; }
                catch (error) { return "blocked"; }
            }"""
        )
        missing = await page.evaluate(
            """async () => {
                try { await fetch("/templates/../browser_pool.py"); return "fetched"; }
                catch (error) { return "blocked"; }
            }"""
        )

    assert local == 200
    assert external == "blocked"
    assert missing == "blocked"


@pytest.mark.parametrize("medium", list(Medium))
def test_default_background(typesetter: PlaywrightTypesetter, medium: Medium) -> None:
    png = typesetter.default_background(medium)

    assert _image(png).size == (WIDTH, HEIGHT)


@pytest.mark.parametrize(
    ("css", "loaded"),
    [
        ("@import url('/templates/base.css');", True),
        ("@font-face { font-family: 'Noto Serif JP'; src: url('/fonts/Missing.ttf'); }", False),
    ],
)
async def test_同梱フォントの読み込みを判定する(
    browser_pool: BrowserPool, css: str, loaded: bool
) -> None:
    html = (
        "<!DOCTYPE html><html><head><style>" + css + "</style></head>"
        "<body style=\"font-family: 'Noto Serif JP'\">紙面</body></html>"
    )
    async with browser_pool.new_page(200, 200) as page:
        await serve_locally(page, html, {})
        await page.goto(PAGE_URL)
        await page.evaluate("() => document.fonts.ready.then(() => true)")

        assert await page.evaluate(FONT_LOADED_SCRIPT) is loaded


@pytest.mark.parametrize(
    ("medium", "title_length", "headline_length", "body_length"),
    [(Medium.KAWARABAN, 12, 20, 300), (Medium.TATEFUDA, 10, 0, 150)],
)
async def test_媒体仕様の上限の長さの文章が枠に収まる(
    typesetter: PlaywrightTypesetter,
    store: InMemoryAssetStore,
    medium: Medium,
    title_length: int,
    headline_length: int,
    body_length: int,
) -> None:
    # 実際のAIは仕様の上限に近い長さで書く。表題・見出しは画数の多い漢字で確かめる
    request = _request(typesetter, store, medium)
    article = replace(
        request.article,
        title="龍馬暗殺事件顛末記録書"[:title_length].ljust(title_length, "龍"),
        headline=("坂本龍馬刺客の刃に倒れる京大騒然" * 2)[:headline_length]
        if headline_length
        else None,
        body=("本日京の近江屋にて龍馬殿が刺客に襲われ申した。" * 20)[:body_length],
    )

    result = await typesetter.typeset(replace(request, article=article))

    assert result.decision.action is FontScaleAction.ACCEPT, result.report
