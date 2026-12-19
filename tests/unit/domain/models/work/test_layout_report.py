"""組版の検査結果（LayoutReport）のテスト."""

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.work.layout_report import LayoutReport

BODY = ElementKind.BODY
TITLE = ElementKind.TITLE


def a_report(
    overflowing: frozenset[ElementKind] = frozenset(),
    overlapping: frozenset[ElementKind] = frozenset(),
    scales: dict[ElementKind, float] | None = None,
    width: int = 1536,
    height: int = 2048,
) -> LayoutReport:
    return LayoutReport(
        overflowing_elements=overflowing,
        overlapping_elements=overlapping,
        applied_font_scale={TITLE: 1.0, BODY: 1.0} if scales is None else scales,
        width=width,
        height=height,
    )


def test_はみ出しも重なりもなければ問題なし() -> None:
    assert a_report().is_clean


@pytest.mark.parametrize(
    ("overflowing", "overlapping"),
    [(frozenset({BODY}), frozenset()), (frozenset(), frozenset({BODY, TITLE}))],
)
def test_はみ出しか重なりがあれば問題あり(
    overflowing: frozenset[ElementKind], overlapping: frozenset[ElementKind]
) -> None:
    assert not a_report(overflowing, overlapping).is_clean


def test_問題のある要素の和集合を返す() -> None:
    report = a_report(frozenset({BODY}), frozenset({TITLE, BODY}))

    assert report.problem_elements == frozenset({BODY, TITLE})


@pytest.mark.parametrize("element", [ElementKind.BACKGROUND, ElementKind.ILLUSTRATION])
def test_画像の構成要素ははみ出しの対象にできない(element: ElementKind) -> None:
    with pytest.raises(ValueError, match="文章"):
        a_report(overflowing=frozenset({element}))


def test_画像の構成要素は倍率を持てない() -> None:
    with pytest.raises(ValueError, match="文章"):
        a_report(scales={ElementKind.BACKGROUND: 1.0})


@pytest.mark.parametrize("scale", [0.0, -0.1, 1.01])
def test_倍率は0より大きく1以下(scale: float) -> None:
    with pytest.raises(ValueError, match="倍率"):
        a_report(scales={BODY: scale})


@pytest.mark.parametrize("scale", [0.01, 0.8, 1.0])
def test_倍率の境界値を受け付ける(scale: float) -> None:
    assert a_report(scales={BODY: scale}).applied_font_scale[BODY] == scale


@pytest.mark.parametrize(("width", "height"), [(0, 2048), (1536, -1)])
def test_画像のサイズは正の値(width: int, height: int) -> None:
    with pytest.raises(ValueError, match="サイズ"):
        a_report(width=width, height=height)


def test_解像度が設定と一致するか照合できる() -> None:
    report = a_report(width=1536, height=2048)

    assert report.matches_size(1536, 2048)
    assert not report.matches_size(1536, 2047)


def test_倍率は読み取り専用で入力の辞書と切り離される() -> None:
    scales = {BODY: 1.0}
    report = a_report(scales=scales)
    scales[BODY] = 0.5

    assert report.applied_font_scale[BODY] == 1.0
    with pytest.raises(TypeError):
        report.applied_font_scale[BODY] = 0.9  # type: ignore[index]
