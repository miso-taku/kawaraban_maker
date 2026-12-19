"""ブラウザでの組版を含めた新規生成の統合テスト（フェイクAI・一時DB・ローカルの素材保存）."""

import io
import logging
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PIL import Image

from kawaraban_maker.application.usecases.run_generation_job import RunGenerationJob
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobStatus
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.generation_settings import GenerationSettings
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.services.issue_date_notation import IssueDateNotation
from kawaraban_maker.infrastructure.ai.fake.fake_agents import (
    FAKE_MODEL_NAMES,
    FAKE_PROMPT_VERSIONS,
    FakeEditorInChief,
    FakeHistoricalReviewer,
    FakeHistoryResearcher,
    FakeIllustrator,
    FakeReporter,
)
from kawaraban_maker.infrastructure.assets.local_asset_store import LocalAssetStore
from kawaraban_maker.infrastructure.calendar.table_japanese_calendar import TableJapaneseCalendar
from kawaraban_maker.infrastructure.clock import SystemClock
from kawaraban_maker.infrastructure.config.settings import Settings
from kawaraban_maker.infrastructure.persistence.sqlite_generation_job_repository import (
    SqliteGenerationJobRepository,
)
from kawaraban_maker.infrastructure.persistence.sqlite_work_repository import SqliteWorkRepository
from kawaraban_maker.infrastructure.typesetting.browser_pool import BrowserPool
from kawaraban_maker.infrastructure.typesetting.playwright_typesetter import PlaywrightTypesetter
from kawaraban_maker.infrastructure.workflow.pydantic_graph_workflow import (
    PydanticGraphWorkflow,
    WorkflowDeps,
)
from kawaraban_maker.presentation.bootstrap.container import prepare_storage

logger = logging.getLogger(__name__)

pytestmark = pytest.mark.typesetting


@pytest.mark.parametrize("medium", list(Medium))
async def test_フェイクAIで新規生成が完了し作品と画像が保存される(
    browser_pool: BrowserPool, tmp_path: Path, medium: Medium
) -> None:
    settings = Settings(data_dir=tmp_path / "data")
    database = prepare_storage(settings)
    jobs, works = SqliteGenerationJobRepository(database), SqliteWorkRepository(database)
    assets = LocalAssetStore(settings.assets_dir)
    clock = SystemClock()
    width, height = settings.canvas.width, settings.canvas.height
    workflow = PydanticGraphWorkflow(
        WorkflowDeps(
            history_researcher=FakeHistoryResearcher(clock),
            editor_in_chief=FakeEditorInChief(),
            reporter=FakeReporter(),
            illustrator=FakeIllustrator((width, height)),
            historical_reviewer=FakeHistoricalReviewer(clock),
            typesetter=PlaywrightTypesetter(browser_pool, assets, width, height),
            assets=assets,
            jobs=jobs,
            works=works,
            issue_date_notation=IssueDateNotation(TableJapaneseCalendar()),
            score_threshold=60,
            max_revisions=3,
        )
    )
    job = GenerationJob.create_new_work(
        GenerationSettings(
            EventQuery("黒船来航"),
            medium,
            Publisher.default(),
            None,
            FAKE_MODEL_NAMES,
            FAKE_PROMPT_VERSIONS,
        ),
        datetime.now(UTC),
    )
    jobs.save(job)

    started = time.perf_counter()
    await RunGenerationJob(jobs, works, workflow, clock).execute(job.id)
    elapsed = time.perf_counter() - started
    logger.warning("フェイクAIでの新規生成（%s）: %.1f秒", medium.value, elapsed)

    done = jobs.find_by_id(job.id)
    assert done is not None
    assert done.failure is None
    assert done.status is JobStatus.SUCCEEDED
    assert done.work_id is not None
    work = works.find_by_id(done.work_id)
    assert work is not None
    version = work.latest_version
    assert version.issue_date.display_text.startswith("嘉永六年")
    with Image.open(io.BytesIO(assets.read(version.assets.composite.asset_id))) as image:
        assert image.size == (width, height)
    assert assets.read(version.assets.thumbnail.asset_id)
    assert (version.assets.illustration is not None) is (medium is Medium.KAWARABAN)
    assert elapsed < 15
