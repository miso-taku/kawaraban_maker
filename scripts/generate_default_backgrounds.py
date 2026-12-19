"""テンプレート既定の背景PNG（和紙・木板）を生成して同梱先に書き出す.

使い方: uv run python scripts/generate_default_backgrounds.py
"""

from pathlib import Path

from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.infrastructure.config.settings import CanvasConfig
from kawaraban_maker.infrastructure.typesetting.default_backgrounds import (
    generate_default_background,
)

OUTPUT_DIR = (
    Path(__file__).resolve().parents[1]
    / "src/kawaraban_maker/infrastructure/typesetting/templates/backgrounds"
)


def main() -> None:
    canvas = CanvasConfig()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for medium in Medium:
        path = OUTPUT_DIR / f"{medium.value}.png"
        path.write_bytes(generate_default_background(medium, canvas.width, canvas.height))
        print(f"{path} を書き出しました")


if __name__ == "__main__":
    main()
