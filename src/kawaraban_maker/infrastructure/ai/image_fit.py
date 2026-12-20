"""PNGを組版枠のサイズに合わせる（Pillow）."""

import io

from PIL import Image, ImageOps, UnidentifiedImageError


def fit_png(png: bytes, size: tuple[int, int]) -> bytes:
    """PNGを size に合わせる. 縦横比が違えば中心を切り抜いて拡縮する.

    Raises:
        ValueError: 画像として読めない・PNGでない場合。
    """
    try:
        with Image.open(io.BytesIO(png)) as image:
            if image.format != "PNG":
                raise ValueError("PNG形式の画像ではありません")
            if image.size == size:
                return png
            fitted = ImageOps.fit(image.convert("RGB"), size, Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("画像として読めません") from error
    buffer = io.BytesIO()
    fitted.save(buffer, format="PNG")
    return buffer.getvalue()


def to_grayscale_png(png: bytes) -> bytes:
    """PNGを白黒（グレースケール）にする. 大きさは変えない.

    Raises:
        ValueError: 画像として読めない・PNGでない場合。
    """
    try:
        with Image.open(io.BytesIO(png)) as image:
            if image.format != "PNG":
                raise ValueError("PNG形式の画像ではありません")
            gray = image.convert("L")
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("画像として読めません") from error
    buffer = io.BytesIO()
    gray.save(buffer, format="PNG")
    return buffer.getvalue()
