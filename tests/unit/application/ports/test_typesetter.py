"""組版のポート（Typesetter）の入出力のテスト."""

import pytest

from kawaraban_maker.application.ports.typesetter import TypesetRequest, TypesetResult, Typesetter
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.domain.models.work.layout_report import LayoutReport
from kawaraban_maker.domain.services.font_scale_policy import FontScaleAction, FontScaleDecision
from tests.fakes.builders import an_article, an_asset


def _request(
    medium: Medium, background_kind: AssetKind = AssetKind.BACKGROUND, illustration: bool = True
) -> TypesetRequest:
    return TypesetRequest(
        article=an_article(medium),
        publisher=Publisher.default(),
        issue_date_text="嘉永六年六月三日",
        background=an_asset(background_kind),
        illustration=an_asset(AssetKind.ILLUSTRATION) if illustration else None,
    )


def test_抽象クラスは直接インスタンス化できない() -> None:
    with pytest.raises(TypeError):
        Typesetter()  # type: ignore[abstract]


def test_瓦版は挿絵つき立て札は挿絵なしで作れる() -> None:
    assert _request(Medium.KAWARABAN).medium is Medium.KAWARABAN
    assert _request(Medium.TATEFUDA, illustration=False).illustration is None


@pytest.mark.parametrize(
    ("medium", "illustration"), [(Medium.KAWARABAN, False), (Medium.TATEFUDA, True)]
)
def test_挿絵の有無が媒体仕様と違えば作れない(medium: Medium, illustration: bool) -> None:
    with pytest.raises(ValueError, match="挿絵"):
        _request(medium, illustration=illustration)


def test_背景に背景以外の素材は使えない() -> None:
    with pytest.raises(ValueError, match="背景"):
        _request(Medium.KAWARABAN, background_kind=AssetKind.THUMBNAIL)


def test_挿絵に挿絵以外の素材は使えない() -> None:
    with pytest.raises(ValueError, match="挿絵"):
        TypesetRequest(
            article=an_article(Medium.KAWARABAN),
            publisher=Publisher.default(),
            issue_date_text="嘉永六年",
            background=an_asset(AssetKind.BACKGROUND),
            illustration=an_asset(AssetKind.BACKGROUND),
        )


def test_発行日の表記は必須() -> None:
    with pytest.raises(ValueError, match="発行日"):
        TypesetRequest(
            article=an_article(Medium.TATEFUDA),
            publisher=Publisher.default(),
            issue_date_text=" ",
            background=an_asset(AssetKind.BACKGROUND),
            illustration=None,
        )


SCALES = {ElementKind.BODY: 0.8}


def _report(overflowing: frozenset[ElementKind] = frozenset()) -> LayoutReport:
    return LayoutReport(overflowing, frozenset(), {ElementKind.BODY: 0.8}, 10, 20)


def test_組版結果は収まったか短縮が必要かのどちらか() -> None:
    TypesetResult(b"png", b"thumb", _report(), FontScaleDecision(FontScaleAction.ACCEPT, SCALES))
    TypesetResult(
        b"png",
        b"thumb",
        _report(frozenset({ElementKind.BODY})),
        FontScaleDecision(
            FontScaleAction.SHORTEN, SCALES, elements_to_shorten=frozenset({ElementKind.BODY})
        ),
    )


def test_倍率の変更途中の判断は組版結果にできない() -> None:
    decision = FontScaleDecision(FontScaleAction.RESCALE, {ElementKind.BODY: 0.95})

    with pytest.raises(ValueError, match="判断"):
        TypesetResult(b"png", b"thumb", _report(frozenset({ElementKind.BODY})), decision)


def test_問題があるのに受け入れた組版結果は作れない() -> None:
    with pytest.raises(ValueError, match="判断"):
        TypesetResult(
            b"png",
            b"thumb",
            _report(frozenset({ElementKind.BODY})),
            FontScaleDecision(FontScaleAction.ACCEPT, SCALES),
        )


def test_問題がないのに短縮を求める組版結果は作れない() -> None:
    decision = FontScaleDecision(
        FontScaleAction.SHORTEN, SCALES, elements_to_shorten=frozenset({ElementKind.BODY})
    )

    with pytest.raises(ValueError, match="判断"):
        TypesetResult(b"png", b"thumb", _report(), decision)
