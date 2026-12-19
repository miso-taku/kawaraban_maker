"""完成画像のサムネイル."""

import io

from PIL import Image, UnidentifiedImageError

THUMBNAIL_WIDTH = 384


def make_thumbnail(png: bytes, width: int = THUMBNAIL_WIDTH) -> bytes:
    """縦横比を保って幅 `width` に縮小した PNG を返す. PNG でなければ ValueError."""
    if width <= 0:
        raise ValueError("サムネイルの幅は正の値で指定してください")
    try:
        with Image.open(io.BytesIO(png)) as image:
            if image.format != "PNG":
                raise ValueError("サムネイルの元画像はPNGで指定してください")
            height = max(1, round(image.height * width / image.width))
            resized = image.resize((width, height), Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("サムネイルの元画像をPNGとして読み取れません") from error
    buffer = io.BytesIO()
    resized.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
