"""固定テンプレートの描画（TemplateRenderer）のテスト."""

from dataclasses import replace

import pytest

from kawaraban_maker.application.ports.typesetter import TypesetRequest
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.domain.services.font_scale_policy import FontScalePolicy
from kawaraban_maker.infrastructure.typesetting.template_renderer import (
    AI_CREATION_NOTICE,
    TemplateRenderer,
)
from tests.fakes.builders import an_article, an_asset


def a_request(medium: Medium = Medium.KAWARABAN, body: str | None = None) -> TypesetRequest:
    article = an_article(medium)
    if body is not None:
        article = replace(article, body=body)
    return TypesetRequest(
        article=article,
        publisher=Publisher("江戸瓦版屋"),
        issue_date_text="嘉永六年六月三日",
        background=an_asset(AssetKind.BACKGROUND),
        illustration=an_asset(AssetKind.ILLUSTRATION) if medium is Medium.KAWARABAN else None,
    )


def _render(request: TypesetRequest, scales: dict[ElementKind, float] | None = None) -> str:
    renderer = TemplateRenderer(1536, 2048)
    return renderer.render(request, scales or FontScalePolicy().initial_scales(request.medium))


@pytest.mark.parametrize("medium", list(Medium))
def test_AIによる創作の表記が必ず入る(medium: Medium) -> None:
    assert AI_CREATION_NOTICE == "AIによる創作"
    assert AI_CREATION_NOTICE in _render(a_request(medium))


@pytest.mark.parametrize("medium", list(Medium))
def test_記事と発行元と発行日を配置する(medium: Medium) -> None:
    request = a_request(medium)

    html = _render(request)

    assert request.article.title in html
    assert "江戸瓦版屋" in html
    assert "嘉永六年六月三日" in html
    assert f"/templates/{medium.value}.css" in html
    assert f"/assets/{request.background.asset_id}" in html


def test_瓦版は見出しと挿絵を置く() -> None:
    request = a_request(Medium.KAWARABAN)

    html = _render(request)

    assert 'data-element="headline"' in html
    assert request.article.headline is not None and request.article.headline in html
    assert request.illustration is not None
    assert f"/assets/{request.illustration.asset_id}" in html


def test_立て札は見出しと挿絵の領域を持たない() -> None:
    html = _render(a_request(Medium.TATEFUDA))

    assert 'data-element="headline"' not in html
    assert "illustration" not in html


def test_記事の文字列はエスケープする() -> None:
    html = _render(a_request(body="<script>alert('x')</script>" + "あ" * 150))

    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_本文の改行を保つ() -> None:
    html = _render(a_request(body="一行目\n二行目" + "あ" * 150))

    assert "一行目\n二行目" in html


def test_要素ごとの倍率をCSS変数で渡す() -> None:
    scales = FontScalePolicy().initial_scales(Medium.KAWARABAN) | {ElementKind.BODY: 0.85}

    html = _render(a_request(), scales)

    assert 'data-element="body" style="--scale: 0.85"' in html
    assert 'data-element="title" style="--scale: 1.00"' in html


def test_キャンバスの大きさを指定する() -> None:
    html = _render(a_request())

    assert "--canvas-width: 1536px" in html
    assert "--canvas-height: 2048px" in html


@pytest.mark.parametrize("medium", list(Medium))
def test_ページ自身の資源以外を読み込まないCSPを入れる(medium: Medium) -> None:
    html = _render(a_request(medium))

    assert 'http-equiv="Content-Security-Policy"' in html
    assert "default-src 'none'" in html
