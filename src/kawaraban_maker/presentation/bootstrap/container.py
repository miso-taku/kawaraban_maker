"""Composition Root: 設定・ログを用意してアプリを組み立てる.

presentation 層のうち、infrastructure 層の実装を import してよいのはこのパッケージだけ
（docs/repository-structure.md 8.1節）。
"""

import logging
import tomllib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI
from pydantic import ValidationError

from kawaraban_maker.application.usecases.download_finished_image import DownloadFinishedImage
from kawaraban_maker.application.usecases.edit_version_manually import EditVersionManually
from kawaraban_maker.application.usecases.get_active_generation_job import (
    GetActiveGenerationJob,
)
from kawaraban_maker.application.usecases.get_asset import GetAsset
from kawaraban_maker.application.usecases.get_generation_job import GetGenerationJob
from kawaraban_maker.application.usecases.get_historical_commentary import (
    GetHistoricalCommentary,
)
from kawaraban_maker.application.usecases.get_work import GetWork
from kawaraban_maker.application.usecases.get_work_version import GetWorkVersion
from kawaraban_maker.application.usecases.list_works import ListWorks
from kawaraban_maker.application.usecases.recover_interrupted_jobs import (
    RecoverInterruptedJobs,
)
from kawaraban_maker.application.usecases.run_generation_job import RunGenerationJob
from kawaraban_maker.application.usecases.start_new_work_generation import (
    StartNewWorkGeneration,
)
from kawaraban_maker.application.usecases.start_regeneration import StartRegeneration
from kawaraban_maker.domain.services.issue_date_notation import IssueDateNotation
from kawaraban_maker.infrastructure.assets.local_asset_store import LocalAssetStore
from kawaraban_maker.infrastructure.calendar.table_japanese_calendar import TableJapaneseCalendar
from kawaraban_maker.infrastructure.clock import SystemClock
from kawaraban_maker.infrastructure.config.pricing import load_price_table
from kawaraban_maker.infrastructure.config.settings import Settings, load_settings
from kawaraban_maker.infrastructure.logging.setup import configure_logging
from kawaraban_maker.infrastructure.persistence.backup import BackupManager
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.database_setup import initialize_database
from kawaraban_maker.infrastructure.persistence.migrator import Migrator
from kawaraban_maker.infrastructure.persistence.sqlite_generation_job_repository import (
    SqliteGenerationJobRepository,
)
from kawaraban_maker.infrastructure.persistence.sqlite_work_query_service import (
    SqliteWorkQueryService,
)
from kawaraban_maker.infrastructure.persistence.sqlite_work_repository import SqliteWorkRepository
from kawaraban_maker.infrastructure.typesetting.browser_pool import BrowserPool
from kawaraban_maker.infrastructure.typesetting.playwright_typesetter import PlaywrightTypesetter
from kawaraban_maker.infrastructure.workflow.job_runner import JobRunner
from kawaraban_maker.infrastructure.workflow.pydantic_graph_workflow import (
    PydanticGraphWorkflow,
    WorkflowDeps,
)
from kawaraban_maker.presentation.api.app import AppOptions, Lifespan, create_app
from kawaraban_maker.presentation.api.services import GenerationServices, WorkServices
from kawaraban_maker.presentation.bootstrap.agents import build_agents

logger = logging.getLogger(__name__)

# src/kawaraban_maker/presentation/bootstrap/container.py から見たリポジトリルート
PROJECT_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


def prepare_storage(settings: Settings) -> SqliteDatabase:
    """データディレクトリを用意し、DBのバックアップとマイグレーションを行う."""
    settings.assets_dir.mkdir(parents=True, exist_ok=True)
    database = SqliteDatabase(settings.database_path)
    backups = BackupManager(settings.database_path, settings.backups_dir)
    initialize_database(database, Migrator(database), backups, datetime.now(UTC))
    return database


def build_app(
    settings: Settings,
    frontend_dist: Path | None = DEFAULT_FRONTEND_DIST,
    browser_pool: BrowserPool | None = None,
) -> FastAPI:
    """設定からアプリを組み立てる.

    ログ設定とDBの準備（冪等）の後、前回の終了時に進行中だったジョブを失敗にする。
    """
    configure_logging(settings.data_dir / "logs")
    database = prepare_storage(settings)
    clock = SystemClock()
    jobs = SqliteGenerationJobRepository(database)
    works = SqliteWorkRepository(database)
    RecoverInterruptedJobs(jobs, clock).execute()

    pool = browser_pool or BrowserPool()
    assets = LocalAssetStore(settings.assets_dir)
    canvas = settings.canvas
    agents = build_agents(settings, clock, load_price_table())
    typesetter = PlaywrightTypesetter(pool, assets, canvas.width, canvas.height)
    deps = WorkflowDeps(
        history_researcher=agents.history_researcher,
        editor_in_chief=agents.editor_in_chief,
        reporter=agents.reporter,
        illustrator=agents.illustrator,
        historical_reviewer=agents.historical_reviewer,
        typesetter=typesetter,
        assets=assets,
        jobs=jobs,
        works=works,
        issue_date_notation=IssueDateNotation(TableJapaneseCalendar()),
        score_threshold=settings.generation.review_score_threshold,
        max_revisions=settings.generation.max_revisions,
    )
    workflow = PydanticGraphWorkflow(deps)
    runner = JobRunner(RunGenerationJob(jobs, works, workflow, clock).execute)
    max_revisions = settings.generation.max_revisions
    services = GenerationServices(
        start_new_work=StartNewWorkGeneration(
            jobs, runner, clock, agents.model_names, agents.prompt_versions, max_revisions
        ),
        start_regeneration=StartRegeneration(
            jobs, works, runner, clock, agents.model_names, agents.prompt_versions, max_revisions
        ),
        get_job=GetGenerationJob(jobs, works, max_revisions),
        get_active_job=GetActiveGenerationJob(jobs, max_revisions),
    )
    work_services = WorkServices(
        list_works=ListWorks(SqliteWorkQueryService(database)),
        get_work=GetWork(works),
        get_version=GetWorkVersion(works),
        get_commentary=GetHistoricalCommentary(works),
        download_image=DownloadFinishedImage(works, assets),
        get_asset=GetAsset(assets),
        edit_version=EditVersionManually(works, jobs, assets, typesetter, clock),
    )
    options = AppOptions(fake_ai=settings.fake_ai, frontend_dist=frontend_dist)
    return create_app(options, services, _lifespan(pool, runner), work_services)


def _lifespan(pool: BrowserPool, runner: JobRunner) -> Lifespan:
    """起動時に組版用のブラウザを起動し、終了時に実行中のジョブを取り消してブラウザを閉じる.

    ブラウザを起動できなくてもアプリは起動する（生成は組版の工程で失敗として記録される）。
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            await pool.start()
        except Exception as error:
            logger.warning("組版用のブラウザを起動できませんでした: %s", error)
        try:
            yield
        finally:
            await runner.shutdown()
            await pool.stop()

    return lifespan


def create_default_app() -> FastAPI:
    """uvicorn のアプリファクトリ. --reload の子プロセスでもここから設定を読む."""
    return build_app(load_settings())


class ConfigurationError(Exception):
    """設定ファイル・環境変数の値が不正."""


def load_server_address() -> tuple[str, int]:
    """待ち受けアドレスとポートを返す. ホストは常に 127.0.0.1.

    Raises:
        ConfigurationError: 設定が読み込めない・値が不正な場合。
    """
    try:
        settings = load_settings()
    except (ValidationError, tomllib.TOMLDecodeError) as exc:
        raise ConfigurationError(str(exc)) from exc
    return settings.host, settings.port
