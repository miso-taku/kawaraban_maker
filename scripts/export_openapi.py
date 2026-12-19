"""FastAPI の OpenAPI スキーマを標準出力へ JSON で書き出す.

フロントエンドの型（`frontend/src/api/schema.d.ts`）を生成するための入力。
`cd frontend && npm run gen:api` から呼ばれる。
"""

import json
import sys
from types import SimpleNamespace
from typing import Any, cast

from kawaraban_maker.presentation.api.app import (
    AppOptions,
    GenerationServices,
    WorkServices,
    create_app,
)


def build_schema() -> dict[str, Any]:
    """全ルーターを登録したアプリの OpenAPI スキーマを返す.

    スキーマの生成にユースケースは呼ばれないため、サービスは空のダミーでよい
    （手動編集は登録の有無を見るため、ダミーを渡す）。
    """
    app = create_app(
        AppOptions(),
        cast(GenerationServices, object()),
        work_services=cast(WorkServices, SimpleNamespace(edit_version=object())),
    )
    return app.openapi()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    json.dump(build_schema(), sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
