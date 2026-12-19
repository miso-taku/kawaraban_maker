"""ページ内の計測結果を LayoutReport に変換する腐敗防止層."""

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from kawaraban_maker.application.ports.typesetter import TypesettingError
from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.work.layout_report import (
    TYPESET_TEXT_ELEMENTS,
    LayoutReport,
)

# page.evaluate に渡す計測スクリプト（はみ出し・重なり・紙面のサイズ）
LAYOUT_PROBE_SCRIPT = (Path(__file__).parent / "layout_probe.js").read_text(encoding="utf-8")


def to_layout_report(
    result: Mapping[str, Any], scales: Mapping[ElementKind, float]
) -> LayoutReport:
    """計測結果 `{"overflowing", "overlapping", "width", "height"}` を LayoutReport にする."""
    try:
        overflowing = _elements(result["overflowing"])
        overlapping = _elements(result["overlapping"])
        width = int(result["width"])
        height = int(result["height"])
    except (KeyError, TypeError, ValueError) as error:
        raise TypesettingError(f"組版の計測結果を読み取れません: {error}") from error
    try:
        return LayoutReport(overflowing, overlapping, scales, width, height)
    except ValueError as error:
        raise TypesettingError(f"組版の計測結果が不正です: {error}") from error


def _elements(names: Iterable[str]) -> frozenset[ElementKind]:
    elements = set()
    for name in names:
        try:
            element = ElementKind(name)
        except ValueError:
            element = None
        if element not in TYPESET_TEXT_ELEMENTS:
            raise TypesettingError(f"計測結果に未知の構成要素があります: {name}")
        elements.add(element)
    return frozenset(elements)
