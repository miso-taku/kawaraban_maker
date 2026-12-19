"""生成ジョブの実行（UC-02）のテスト."""

import asyncio
import logging
from uuid import uuid4

import pytest

from kawaraban_maker.application.ports.agent_result import AIServiceError
from kawaraban_maker.application.ports.generation_workflow import GenerationFailedError
from kawaraban_maker.application.ports.typesetter import TypesettingError
from kawaraban_maker.application.usecases.run_generation_job import RunGenerationJob
from kawaraban_maker.domain.exceptions import EventNotIdentifiedError, InsufficientSourcesError
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobStatus, JobStep
from kawaraban_maker.domain.models.work.work import Work
from tests.fakes.builders import FIXED_NOW, a_new_work_job, a_running_job
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_workflow import FakeWorkflow
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository


class FailingWorkRepository(InMemoryWorkRepository):
    def __init__(self) -> None:
        super().__init__()
        self.deleted: list[object] = []

    def save(self, work: Work) -> None:
        raise OSError("disk full")


class FailingOnSucceedJobRepository(InMemoryGenerationJobRepository):
    """完了の保存だけ失敗する（fail_all なら失敗の保存も失敗する）."""

    def __init__(self, fail_all: bool = False) -> None:
        super().__init__()
        self._fail_all = fail_all

    def save(self, job: GenerationJob) -> None:
        if job.status is JobStatus.SUCCEEDED or (self._fail_all and job.status is JobStatus.FAILED):
            raise OSError("database is locked")
        super().save(job)


@pytest.fixture
def jobs() -> InMemoryGenerationJobRepository:
    return InMemoryGenerationJobRepository()


@pytest.fixture
def works() -> InMemoryWorkRepository:
    return InMemoryWorkRepository()


def _queued(jobs: InMemoryGenerationJobRepository) -> GenerationJob:
    job = a_new_work_job()
    jobs.save(job)
    return job


def _run(
    jobs: InMemoryGenerationJobRepository,
    works: InMemoryWorkRepository,
    error: BaseException | None = None,
    clock: FakeClock | None = None,
) -> RunGenerationJob:
    return RunGenerationJob(jobs, works, FakeWorkflow(jobs, error=error), clock or FakeClock())


def _reload(jobs: InMemoryGenerationJobRepository, job: GenerationJob) -> GenerationJob:
    found = jobs.find_by_id(job.id)
    assert found is not None
    return found


class Test成功:
    async def test_作品と初回バージョンを保存してジョブを完了にする(
        self, jobs: InMemoryGenerationJobRepository, works: InMemoryWorkRepository
    ) -> None:
        job = _queued(jobs)
        clock = FakeClock()

        await _run(jobs, works, clock=clock).execute(job.id)

        done = _reload(jobs, job)
        assert done.status is JobStatus.SUCCEEDED
        assert done.started_at == FIXED_NOW
        assert done.completed_steps == (JobStep.RESEARCHING, JobStep.TYPESETTING, JobStep.SAVING)
        assert done.work_id is not None
        work = works.find_by_id(done.work_id)
        assert work is not None
        assert work.event_query == job.settings.event_query
        assert work.latest_version.number == 1
        assert work.latest_version.version_id == done.result_version_id


class Test失敗:
    @pytest.mark.parametrize(
        ("error", "message", "retryable"),
        [
            (
                EventNotIdentifiedError("internal"),
                "入力された出来事を資料で確認できませんでした。名称を変えてお試しください",
                False,
            ),
            (
                InsufficientSourcesError("internal"),
                "出来事を裏付ける資料が見つかりませんでした",
                False,
            ),
            (
                AIServiceError("AIサービスに接続できませんでした（調査）", True),
                "AIサービスに接続できませんでした（調査）",
                True,
            ),
            (TypesettingError("chromium crashed"), "完成画像を作れませんでした", True),
            (KeyError("secret-api-key"), "予期しないエラーが発生しました", True),
        ],
    )
    async def test_例外を失敗理由にして記録し作品は作らない(
        self,
        jobs: InMemoryGenerationJobRepository,
        works: InMemoryWorkRepository,
        error: Exception,
        message: str,
        retryable: bool,
    ) -> None:
        job = _queued(jobs)

        await _run(jobs, works, error=error).execute(job.id)

        failed = _reload(jobs, job)
        assert failed.status is JobStatus.FAILED
        assert failed.failure == FailureReason(JobStep.TYPESETTING, message, retryable)
        assert failed.work_id is None

    async def test_ワークフローが決めた失敗理由はそのまま使う(
        self, jobs: InMemoryGenerationJobRepository, works: InMemoryWorkRepository
    ) -> None:
        job = _queued(jobs)
        reason = FailureReason(JobStep.REVIEWING, "歴史考証の修正が上限に達しました", True)

        await _run(jobs, works, error=GenerationFailedError(reason)).execute(job.id)

        assert _reload(jobs, job).failure == reason

    async def test_想定外の例外はログに出し内部情報をメッセージに出さない(
        self,
        jobs: InMemoryGenerationJobRepository,
        works: InMemoryWorkRepository,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        job = _queued(jobs)

        with caplog.at_level(logging.ERROR):
            await _run(jobs, works, error=RuntimeError("sk-secret")).execute(job.id)

        failure = _reload(jobs, job).failure
        assert failure is not None
        assert "sk-secret" not in failure.message
        assert str(job.id) in caplog.text

    async def test_作品を保存できなければ保存工程の失敗にする(
        self, jobs: InMemoryGenerationJobRepository
    ) -> None:
        job = _queued(jobs)

        await _run(jobs, FailingWorkRepository()).execute(job.id)

        failed = _reload(jobs, job)
        assert failed.failure == FailureReason(JobStep.SAVING, "作品を保存できませんでした", True)

    async def test_完了を保存できなければ作品を削除して失敗を記録する(
        self, works: InMemoryWorkRepository
    ) -> None:
        jobs = FailingOnSucceedJobRepository()
        job = _queued(jobs)

        await _run(jobs, works).execute(job.id)

        failed = _reload(jobs, job)
        assert failed.status is JobStatus.FAILED
        assert failed.failure == FailureReason(JobStep.SAVING, "作品を保存できませんでした", True)
        assert works._works == {}  # 作品は残らない

    async def test_失敗も保存できなければログに出して終える(
        self, works: InMemoryWorkRepository, caplog: pytest.LogCaptureFixture
    ) -> None:
        jobs = FailingOnSucceedJobRepository(fail_all=True)
        job = _queued(jobs)

        with caplog.at_level(logging.ERROR):
            await _run(jobs, works).execute(job.id)

        assert _reload(jobs, job).status is JobStatus.RUNNING
        assert "失敗を記録できません" in caplog.text


class Test取り消し:
    async def test_取り消しは再送出しジョブは実行中のまま残す(
        self, jobs: InMemoryGenerationJobRepository, works: InMemoryWorkRepository
    ) -> None:
        job = _queued(jobs)

        with pytest.raises(asyncio.CancelledError):
            await _run(jobs, works, error=asyncio.CancelledError()).execute(job.id)

        assert _reload(jobs, job).status is JobStatus.RUNNING

    # 前提: RunGenerationJob._save は await を含まない。await を入れる場合は、
    # JobRunner.shutdown がシールド中の保存を待つようにする
    async def test_保存工程は取り消しから守られる(
        self, jobs: InMemoryGenerationJobRepository
    ) -> None:
        saved = asyncio.Event()
        release = asyncio.Event()

        class SlowWorkRepository(InMemoryWorkRepository):
            def save(self, work: Work) -> None:
                super().save(work)
                saved.set()

        works = SlowWorkRepository()
        job = _queued(jobs)
        usecase = _run(jobs, works)
        original = usecase._save

        async def slow_save(job: GenerationJob, draft: object) -> None:
            await release.wait()
            await original(job, draft)  # type: ignore[arg-type]

        usecase._save = slow_save  # type: ignore[method-assign]
        task = asyncio.create_task(usecase.execute(job.id))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        task.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0.01)

        assert saved.is_set()
        assert _reload(jobs, job).status is JobStatus.SUCCEEDED


class Test実行しないジョブ:
    async def test_受付済みでなければ実行しない(
        self, jobs: InMemoryGenerationJobRepository, works: InMemoryWorkRepository
    ) -> None:
        job = a_running_job(JobStep.WRITING)
        jobs.save(job)
        workflow = FakeWorkflow(jobs)

        await RunGenerationJob(jobs, works, workflow, FakeClock()).execute(job.id)

        assert workflow.runs == 0
        assert _reload(jobs, job).current_step is JobStep.WRITING

    async def test_ジョブがなければ何もしない(
        self, jobs: InMemoryGenerationJobRepository, works: InMemoryWorkRepository
    ) -> None:
        workflow = FakeWorkflow(jobs)

        await RunGenerationJob(jobs, works, workflow, FakeClock()).execute(uuid4())

        assert workflow.runs == 0


class FailingOnStartJobRepository(InMemoryGenerationJobRepository):
    """実行開始（RUNNING）の保存だけ1回失敗する."""

    def __init__(self) -> None:
        super().__init__()
        self._failed = False

    def save(self, job: GenerationJob) -> None:
        if job.status is JobStatus.RUNNING and not self._failed:
            self._failed = True
            raise OSError("database is locked")
        super().save(job)


class Test開始の保存の失敗:
    async def test_開始を保存できなければ失敗を記録し例外を送出しない(
        self, works: InMemoryWorkRepository
    ) -> None:
        jobs = FailingOnStartJobRepository()
        job = _queued(jobs)
        workflow = FakeWorkflow(jobs)

        await RunGenerationJob(jobs, works, workflow, FakeClock()).execute(job.id)

        failed = _reload(jobs, job)
        assert failed.status is JobStatus.FAILED
        assert failed.failure == FailureReason(None, "予期しないエラーが発生しました", True)
        assert workflow.runs == 0
