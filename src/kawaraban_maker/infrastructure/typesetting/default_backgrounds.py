"""テンプレート既定の背景（瓦版: 和紙、立て札: 木板）を決定的に生成する.

画像生成AIを使わず、文字を含まない。同梱PNGは scripts/generate_default_backgrounds.py で作る。
"""

import io
import math
import random

from PIL import Image, ImageFilter

from kawaraban_maker.domain.models.shared.medium import Medium

_SEED = {Medium.KAWARABAN: 1853, Medium.TATEFUDA: 1868}
_WASHI_BASE = (236, 226, 202)  # 生成り色
_WOOD_BASE = (214, 184, 140)  # 白木を古びさせた色（墨の文字が読める明るさ）
_NOISE_CELLS = 8  # 低解像度のむらを何ピクセルごとに置くか


def _noise(rng: random.Random, width: int, height: int, cell: int) -> Image.Image:
    """セル単位の乱数を拡大した、なめらかなむら（グレースケール）."""
    small = Image.new("L", (max(width // cell, 1), max(height // cell, 1)))
    small.putdata([rng.randint(0, 255) for _ in range(small.width * small.height)])
    return small.resize((width, height), Image.Resampling.BICUBIC)


def _washi(rng: random.Random, width: int, height: int) -> Image.Image:
    mottle = _noise(rng, width, height, _NOISE_CELLS * 4)
    fibers = _noise(rng, width, height, 1).filter(ImageFilter.GaussianBlur(0.6))
    base = Image.new("RGB", (width, height), _WASHI_BASE)
    shade = Image.merge("RGB", [Image.blend(mottle, fibers, 0.35)] * 3)
    return Image.blend(base, Image.composite(shade, base, mottle.point(lambda v: 40)), 0.25)


def _wood(rng: random.Random, width: int, height: int) -> Image.Image:
    """縦に木目が流れる板を、数枚の板の継ぎ目つきで描く."""
    phase = rng.uniform(0, math.tau)
    boards = 3
    grain = Image.new("L", (width, 1))
    values = []
    for x in range(width):
        wave = math.sin(x / max(width, 1) * 40 + phase) + 0.5 * math.sin(x / 7 + phase * 2)
        seam = 0.0 if (x * boards // max(width, 1)) == ((x + 2) * boards // max(width, 1)) else -2
        values.append(int(128 + 40 * wave + 50 * seam))
    grain.putdata([min(max(v, 0), 255) for v in values])
    grain = grain.resize((width, height), Image.Resampling.NEAREST)
    mottle = _noise(rng, width, height, _NOISE_CELLS * 2)
    tone = Image.blend(grain, mottle, 0.3)
    dark = tuple(int(c * 0.78) for c in _WOOD_BASE)
    return Image.composite(
        Image.new("RGB", (width, height), _WOOD_BASE),
        Image.new("RGB", (width, height), dark),
        tone,
    )


def generate_default_background(medium: Medium, width: int, height: int) -> bytes:
    """媒体の既定の背景をPNGで返す. 同じ引数なら常に同じバイト列になる.

    Raises:
        ValueError: サイズが正でない場合.
    """
    if width <= 0 or height <= 0:
        raise ValueError("背景のサイズは正の値で指定してください")
    rng = random.Random(_SEED[medium])
    image = _washi(rng, width, height) if medium is Medium.KAWARABAN else _wood(rng, width, height)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
