"""FastAPIアプリの生成."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from kawaraban_maker.presentation.api.error_handlers import register_error_handlers
from kawaraban_maker.presentation.api.frontend import register_frontend
from kawaraban_maker.presentation.api.routers import (
    assets,
    edits,
    generation_jobs,
    health,
    regenerations,
    works,
)
from kawaraban_maker.presentation.api.services import GenerationServices, WorkServices

__all__ = [
    "ALLOWED_HOSTS",
    "AppOptions",
    "GenerationServices",
    "Lifespan",
    "WorkServices",
    "create_app",
]

Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]

# DNSリバインディングで外部サイトからAPIを呼ばれないよう、ループバックのホスト名のみ受け付ける
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]


@dataclass(frozen=True)
class AppOptions:
    """アプリ生成時のオプション.

    Attributes:
        fake_ai: フェイクAIモード（R-07で使用）。
        frontend_dist: ビルド済みフロントエンドのディレクトリ。None なら配信しない。
    """

    fake_ai: bool = False
    frontend_dist: Path | None = None


def create_app(
    options: AppOptions,
    services: GenerationServices | None = None,
    lifespan: Lifespan | None = None,
    work_services: WorkServices | None = None,
) -> FastAPI:
    """FastAPIアプリを生成する.

    Args:
        options: アプリのオプション.
        services: 生成ジョブAPIのユースケース. None なら生成APIを登録しない.
        lifespan: 起動・終了時の処理（ブラウザの起動、実行中ジョブの取り消しなど）.
        work_services: 作品閲覧APIのユースケース. None なら閲覧APIを登録しない.
    """
    app = FastAPI(title="時空報知堂", lifespan=lifespan)
    app.state.options = options
    app.state.services = services
    app.state.work_services = work_services
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
    register_error_handlers(app)
    app.include_router(health.router)
    if services is not None:
        app.include_router(generation_jobs.router)
        app.include_router(regenerations.router)
    if work_services is not None:
        app.include_router(works.router)
        app.include_router(assets.router)
        if work_services.edit_version is not None:
            app.include_router(edits.router)
    register_frontend(app, options.frontend_dist)
    return app
