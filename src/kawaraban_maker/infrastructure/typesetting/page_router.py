"""ページ内リクエストのローカル応答.

描画するページは `http://kawaraban.invalid/` 配下として開き、すべてのリクエストを
ここで決めた応答で返す。決まった場所・規則に合う名前のローカルファイルと、
渡された素材だけを返し、それ以外（外部ホスト・規則外の名前・パストラバーサル）は
None として遮断させる（NFR-23）。
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

_PACKAGE_DIR = Path(__file__).parent
_ORIGIN_SCHEME = "http"
_ORIGIN_HOST = "kawaraban.invalid"
PAGE_URL = f"{_ORIGIN_SCHEME}://{_ORIGIN_HOST}/page.html"
_PAGE_PATH = "/page.html"


@dataclass(frozen=True)
class LocalResponse:
    """ページへ返す応答."""

    content_type: str
    body: bytes


@dataclass(frozen=True)
class _StaticRoute:
    directory: Path
    name_pattern: re.Pattern[str]
    content_type: str


_STATIC_ROUTES: Mapping[str, _StaticRoute] = {
    "templates": _StaticRoute(
        _PACKAGE_DIR / "templates",
        re.compile(r"[a-z0-9_]+\.css"),
        "text/css; charset=utf-8",
    ),
    "fonts": _StaticRoute(
        _PACKAGE_DIR / "fonts",
        re.compile(r"[A-Za-z0-9_-]+\.ttf"),
        "font/ttf",
    ),
    "backgrounds": _StaticRoute(
        _PACKAGE_DIR / "templates" / "backgrounds",
        re.compile(r"[a-z0-9_]+\.png"),
        "image/png",
    ),
}
_ASSET_PREFIX = "assets"


def resolve(url: str, html: str, assets: Mapping[UUID, bytes]) -> LocalResponse | None:
    """URL に対する応答を返す. 返せないもの（遮断すべきもの）は None."""
    parts = urlsplit(url)
    if parts.scheme != _ORIGIN_SCHEME or parts.netloc != _ORIGIN_HOST:
        return None
    if parts.path == _PAGE_PATH:
        return LocalResponse("text/html; charset=utf-8", html.encode("utf-8"))
    segments = parts.path.split("/")
    if len(segments) != 3 or segments[0] != "":
        return None
    _, prefix, name = segments
    if prefix == _ASSET_PREFIX:
        return _resolve_asset(name, assets)
    route = _STATIC_ROUTES.get(prefix)
    if route is None:
        return None
    return _resolve_static(route, name)


def _resolve_asset(name: str, assets: Mapping[UUID, bytes]) -> LocalResponse | None:
    try:
        asset_id = UUID(name)
    except ValueError:
        return None
    data = assets.get(asset_id)
    return None if data is None else LocalResponse("image/png", data)


def _resolve_static(route: _StaticRoute, name: str) -> LocalResponse | None:
    # 名前の規則（英数字・下線・ハイフンと拡張子のみ）でパス区切りや `..` を排除する
    if route.name_pattern.fullmatch(name) is None:
        return None
    path = route.directory / name
    if not path.is_file():
        return None
    return LocalResponse(route.content_type, path.read_bytes())
