"""紙面の文字の色は黒のみ（テンプレートのCSSの検査）."""

import re
from pathlib import Path

import pytest

TEMPLATES = (
    Path(__file__).resolve().parents[4] / "src/kawaraban_maker/infrastructure/typesetting/templates"
)
TEXT_COLOR = re.compile(r"(?<![-\w])color\s*:\s*([^;]+);")


@pytest.mark.parametrize("css", sorted(TEMPLATES.glob("*.css")), ids=lambda path: path.name)
def test_文字の色は黒だけを使う(css: Path) -> None:
    colors = TEXT_COLOR.findall(css.read_text(encoding="utf-8"))

    assert all(color.strip() == "#000" for color in colors), colors


def test_共通の文字色が黒で指定されている() -> None:
    assert TEXT_COLOR.findall((TEMPLATES / "base.css").read_text(encoding="utf-8"))[0] == "#000"
