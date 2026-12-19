"""ビルド済みフロントエンド（frontend/dist）の配信.

/api で始まらないパスで、dist 配下に実在するファイルはそのまま返し、それ以外は
index.html を返す（React Router による画面遷移のため）。
"""

import logging
from pathlib import Path, PurePosixPath

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

logger = logging.getLogger(__name__)

API_PREFIX = "api"
INDEX_FILE = "index.html"


def is_api_path(path: str) -> bool:
    """パス（先頭の / を除く）がAPIのものかを判定する. /api と /api/... のみが該当."""
    return path == API_PREFIX or path.startswith(f"{API_PREFIX}/")


def resolve_static_file(dist: Path, path: str) -> Path | None:
    """dist 配下に実在するファイルを返す. 配下外を指すパスや存在しないファイルは None."""
    root = dist.resolve()
    try:
        candidate = (root / path).resolve()
    except (ValueError, OSError):  # ヌル文字など、パスとして解釈できない
        return None
    if candidate.is_relative_to(root) and candidate.is_file():
        return candidate
    return None


def looks_like_file(path: str) -> bool:
    """最後の要素に拡張子があるパス（例: assets/index.js）か."""
    return PurePosixPath(path).suffix != ""


def register_frontend(app: FastAPI, dist: Path | None) -> None:
    """dist に index.html があれば、静的配信とSPAのフォールバックを登録する.

    APIのルーターを登録した後に呼ぶこと（ルートは登録順に照合される）。
    """
    if dist is None:
        return
    if not (dist / INDEX_FILE).is_file():
        logger.warning("フロントエンドのビルドが見つかりません（npm run build を実行してください）")
        return
    index = dist / INDEX_FILE

    @app.get("/{path:path}", include_in_schema=False)
    def serve_frontend(path: str) -> FileResponse:
        if is_api_path(path):
            raise HTTPException(status_code=404)
        static_file = resolve_static_file(dist, path)
        if static_file is not None:
            return FileResponse(static_file)
        if looks_like_file(path):
            # 画面のパスには拡張子がない。拡張子付きで見つからないのはビルドとの不整合
            raise HTTPException(status_code=404)
        return FileResponse(index)
