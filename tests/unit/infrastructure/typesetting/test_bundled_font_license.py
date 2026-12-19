"""同梱フォントのライセンス文書のテスト（OFL 1.1 は再配布時に本文を添える）."""

from pathlib import Path

import kawaraban_maker.infrastructure.typesetting as typesetting

FONTS_DIR = Path(typesetting.__file__).parent / "fonts"


def test_フォントとともにOFLの本文と著作権表示を同梱する() -> None:
    text = (FONTS_DIR / "OFL.txt").read_text(encoding="utf-8")

    assert (FONTS_DIR / "NotoSerifJP-VF.ttf").exists()
    assert "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007" in text
    assert text.startswith("Copyright 2017-2023 Adobe")
    assert "<Copyright Holder>" not in text
