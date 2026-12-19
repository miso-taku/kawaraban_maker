"""ページ内の計測結果から LayoutReport への変換のテスト."""

import pytest

from kawaraban_maker.application.ports.typesetter import TypesettingError
from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.infrastructure.typesetting.layout_probe import (
    LAYOUT_PROBE_SCRIPT,
    to_layout_report,
)

SCALES = {ElementKind.TITLE: 1.0, ElementKind.BODY: 0.85}


def test_converts_probe_result() -> None:
    result = {
        "overflowing": ["body"],
        "overlapping": ["title", "publisher"],
        "width": 1536,
        "height": 2048,
    }

    report = to_layout_report(result, SCALES)

    assert report.overflowing_elements == {ElementKind.BODY}
    assert report.overlapping_elements == {ElementKind.TITLE, ElementKind.PUBLISHER}
    assert report.applied_font_scale == SCALES
    assert (report.width, report.height) == (1536, 2048)


def test_clean_result() -> None:
    report = to_layout_report(
        {"overflowing": [], "overlapping": [], "width": 10, "height": 20}, SCALES
    )

    assert report.is_clean


@pytest.mark.parametrize("name", ["unknown", "background", "illustration"])
def test_unknown_element_name_is_error(name: str) -> None:
    with pytest.raises(TypesettingError, match="構成要素"):
        to_layout_report(
            {"overflowing": [name], "overlapping": [], "width": 10, "height": 20}, SCALES
        )


def test_malformed_result_is_error() -> None:
    with pytest.raises(TypesettingError, match="計測結果"):
        to_layout_report({"overflowing": []}, SCALES)


def test_probe_script_is_bundled() -> None:
    assert "data-element" in LAYOUT_PROBE_SCRIPT


def test_数値でない計測値は計測結果のエラー() -> None:
    with pytest.raises(TypesettingError, match="計測結果"):
        to_layout_report(
            {"overflowing": [], "overlapping": [], "width": "abc", "height": 20}, SCALES
        )
