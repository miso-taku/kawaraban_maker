"""ジョブの取得（UC-03）と中断ジョブの整理（UC-15）のテスト."""

from uuid import uuid4

import pytest

from kawaraban_maker.application.errors import JobNotFoundError
from kawaraban_maker.application.usecases.get_active_generation_job import (
    GetActiveGenerationJob,
)
from kawaraban_maker.application.usecases.get_generation_job import GetGenerationJob
from kawaraban_maker.application.usecases.recover_interrupted_jobs import (
    INTERRUPTED_MESSAGE,
    RecoverInterruptedJobs,
)
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.job_status import JobStatus, JobStep
from kawaraban_maker.domain.models.work.work import Work
from tests.fakes.builders import FIXED_NOW, a_draft, a_new_work_job, a_running_job
from tests.fakes.fake_clock import FakeClock
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository


@pytest.fixture
def jobs() -> InMemoryGenerationJobRepository:
    return InMemoryGenerationJobRepository()


@pytest.fixture
def works() -> InMemoryWorkRepository:
    return InMemoryWorkRepository()


class TestGetGenerationJob:
    def test_ジョブの表示内容と設定の上限を返す(
        self, jobs: InMemoryGenerationJobRepository, works: InMemoryWorkRepository
    ) -> None:
        job = a_running_job(JobStep.WRITING)
        jobs.save(job)

        view = GetGenerationJob(jobs, works, max_revisions=2).execute(job.id)

        assert view.job_id == job.id
        assert view.current_step == "writing"
        assert view.max_revisions == 2
        assert view.result is None

    def test_完了したジョブは結果のバージョン番号を返す(
        self, jobs: InMemoryGenerationJobRepository, works: InMemoryWorkRepository
    ) -> None:
        job = a_running_job(JobStep.SAVING)
        work = Work.create_from_first_version(job.settings.event_query, a_draft(), FIXED_NOW)
        works.save(work)
        job.succeed(work.id, work.latest_version.version_id, FIXED_NOW)
        jobs.save(job)

        view = GetGenerationJob(jobs, works, max_revisions=3).execute(job.id)

        assert view.result is not None
        assert view.result.work_id == work.id
        assert view.result.version_number == 1

    def test_作品が見つからなければ結果はない(
        self, jobs: InMemoryGenerationJobRepository, works: InMemoryWorkRepository
    ) -> None:
        job = a_running_job(JobStep.SAVING)
        job.succeed(uuid4(), uuid4(), FIXED_NOW)
        jobs.save(job)

        view = GetGenerationJob(jobs, works, max_revisions=3).execute(job.id)

        assert view.status == "succeeded"
        assert view.result is None

    def test_ジョブがなければJobNotFoundError(
        self, jobs: InMemoryGenerationJobRepository, works: InMemoryWorkRepository
    ) -> None:
        with pytest.raises(JobNotFoundError):
            GetGenerationJob(jobs, works, max_revisions=3).execute(uuid4())


class TestGetActiveGenerationJob:
    def test_進行中のジョブを返す(self, jobs: InMemoryGenerationJobRepository) -> None:
        job = a_new_work_job()
        jobs.save(job)

        view = GetActiveGenerationJob(jobs, max_revisions=3).execute()

        assert view is not None
        assert view.job_id == job.id
        assert view.max_revisions == 3

    def test_進行中のジョブがなければNone(self, jobs: InMemoryGenerationJobRepository) -> None:
        job = a_running_job(JobStep.RESEARCHING)
        job.fail(FailureReason(JobStep.RESEARCHING, "失敗", True), FIXED_NOW)
        jobs.save(job)

        assert GetActiveGenerationJob(jobs, max_revisions=3).execute() is None


class TestRecoverInterruptedJobs:
    def test_進行中のジョブを工程付きで失敗にして件数を返す(
        self, jobs: InMemoryGenerationJobRepository
    ) -> None:
        running = a_running_job(JobStep.WRITING)
        queued = a_new_work_job()
        jobs.save(running)
        jobs.save(queued)

        count = RecoverInterruptedJobs(jobs, FakeClock()).execute()

        assert count == 2
        assert jobs.find_active() == []
        recovered = jobs.find_by_id(running.id)
        assert recovered is not None
        assert recovered.status is JobStatus.FAILED
        assert recovered.failure == FailureReason(JobStep.WRITING, INTERRUPTED_MESSAGE, True)
        assert recovered.finished_at == FIXED_NOW

    def test_終了したジョブは変えない(self, jobs: InMemoryGenerationJobRepository) -> None:
        job = a_running_job(JobStep.SAVING)
        job.succeed(uuid4(), uuid4(), FIXED_NOW)
        jobs.save(job)

        assert RecoverInterruptedJobs(jobs, FakeClock()).execute() == 0
        found = jobs.find_by_id(job.id)
        assert found is not None
        assert found.status is JobStatus.SUCCEEDED
