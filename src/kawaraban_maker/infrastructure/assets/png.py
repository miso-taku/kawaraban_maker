"""PNGのヘッダーから画像サイズを読む（Pillowを使わない最小限の検査）."""

import struct

_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# シグネチャ(8) + IHDRの長さ(4) + 種類(4) + 幅(4) + 高さ(4)
_HEADER_LENGTH = 24


def read_png_size(data: bytes) -> tuple[int, int]:
    """PNGの幅と高さを返す.

    Raises:
        ValueError: PNGのシグネチャ・先頭のIHDRチャンクがない、またはサイズが0の場合.
    """
    if len(data) < _HEADER_LENGTH or not data.startswith(_SIGNATURE):
        raise ValueError("PNG画像ではありません")
    if data[12:16] != b"IHDR":
        raise ValueError("PNG画像のヘッダー（IHDR）がありません")
    width, height = struct.unpack(">II", data[16:24])
    if width == 0 or height == 0:
        raise ValueError("PNG画像のサイズが0です")
    return width, height
