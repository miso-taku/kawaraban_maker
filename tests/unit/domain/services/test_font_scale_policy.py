"""文字サイズ調整（FontScalePolicy）のテスト."""

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.layout_report import LayoutReport
from kawaraban_maker.domain.services.font_scale_policy import (
    FontScaleAction,
    FontScaleDecision,
    FontScalePolicy,
)

TITLE, BODY, HEADLINE = ElementKind.TITLE, ElementKind.BODY, ElementKind.HEADLINE


def _report(
    scales: dict[ElementKind, float],
    overflowing: set[ElementKind] | None = None,
    overlapping: set[ElementKind] | None = None,
) -> LayoutReport:
    return LayoutReport(
        frozenset(overflowing or ()), frozenset(overlapping or ()), scales, 1536, 2048
    )


@pytest.fixture
def policy() -> FontScalePolicy:
    return FontScalePolicy()


def test_瓦版の初期倍率は文章の全構成要素が1(policy: FontScalePolicy) -> None:
    assert policy.initial_scales(Medium.KAWARABAN) == {
        TITLE: 1.0,
        HEADLINE: 1.0,
        BODY: 1.0,
        ElementKind.PUBLISHER: 1.0,
        ElementKind.ISSUE_DATE: 1.0,
    }


def test_立て札の初期倍率は見出しを含まない(policy: FontScalePolicy) -> None:
    assert HEADLINE not in policy.initial_scales(Medium.TATEFUDA)
    assert BODY in policy.initial_scales(Medium.TATEFUDA)


def test_問題がなければそのまま受け入れる(policy: FontScalePolicy) -> None:
    decision = policy.decide(_report({TITLE: 1.0, BODY: 0.9}))

    assert decision.action is FontScaleAction.ACCEPT
    assert decision.scales == {TITLE: 1.0, BODY: 0.9}
    assert decision.elements_to_shorten == frozenset()


def test_はみ出した要素だけを005下げる(policy: FontScalePolicy) -> None:
    decision = policy.decide(_report({TITLE: 1.0, BODY: 1.0}, overflowing={BODY}))

    assert decision.action is FontScaleAction.RESCALE
    assert decision.scales == {TITLE: 1.0, BODY: 0.95}


def test_倍率は小数2桁に丸めて浮動小数の誤差をためない(policy: FontScalePolicy) -> None:
    scales = {BODY: 1.0}
    for _ in range(3):
        scales = dict(policy.decide(_report(scales, overflowing={BODY})).scales)

    assert scales[BODY] == 0.85


def test_重なった要素も下げる(policy: FontScalePolicy) -> None:
    decision = policy.decide(_report({TITLE: 0.9, BODY: 1.0}, overlapping={TITLE, BODY}))

    assert decision.action is FontScaleAction.RESCALE
    assert decision.scales == {TITLE: 0.85, BODY: 0.95}


def test_下限の要素がなお収まらなければ短縮を求める(policy: FontScalePolicy) -> None:
    decision = policy.decide(_report({TITLE: 0.9, BODY: 0.8}, overflowing={TITLE, BODY}))

    assert decision.action is FontScaleAction.SHORTEN
    assert decision.elements_to_shorten == frozenset({BODY})
    assert decision.scales == {TITLE: 0.9, BODY: 0.8}


def test_下限の直前は下限まで下げる(policy: FontScalePolicy) -> None:
    decision = policy.decide(_report({BODY: 0.85}, overflowing={BODY}))

    assert decision.scales == {BODY: 0.8}


def test_倍率のない要素がはみ出したら初期倍率から下げる(policy: FontScalePolicy) -> None:
    decision = policy.decide(_report({TITLE: 1.0}, overflowing={BODY}))

    assert decision.scales == {TITLE: 1.0, BODY: 0.95}


def test_受け入れ以外の判断に短縮対象を持たせられない() -> None:
    with pytest.raises(ValueError):
        FontScaleDecision(FontScaleAction.RESCALE, {BODY: 0.9}, frozenset({BODY}))


def test_短縮の判断には短縮対象が必要() -> None:
    with pytest.raises(ValueError):
        FontScaleDecision(FontScaleAction.SHORTEN, {BODY: 0.8}, frozenset())


def test_下降は有限回で終わる(policy: FontScalePolicy) -> None:
    scales = policy.initial_scales(Medium.TATEFUDA)
    steps = 0
    while True:
        decision = policy.decide(_report(scales, overflowing={BODY}))
        if decision.action is FontScaleAction.SHORTEN:
            break
        scales = dict(decision.scales)
        steps += 1

    assert steps == 4
    assert scales[BODY] == FontScalePolicy.MIN_SCALE
