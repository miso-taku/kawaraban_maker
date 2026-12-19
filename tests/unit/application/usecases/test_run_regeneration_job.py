"""部分再生成ジョブの実行・保存（UC-04, UC-05）のテスト."""

from uuid import uuid4

from kawaraban_maker.application.usecases.run_generation_job import RunGenerationJob
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStatus
from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.domain.models.work.version_draft import ElementChanges, VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.domain.services.version_draft_factory import VersionDraftFactory
from tests.fakes.builders import FIXED_NOW, a_settings, a_work, an_asset
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_workflow import FakeWorkflow
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository

NEW_BODY = "嘉永六年六月、浦賀沖に異国の大船が並び、人々は驚き騒いだ。" * 6


class FailingSaveWorkRepository(InMemoryWorkRepository):
    def save(self, work: Work) -> None:
        raise OSError("disk full")


def _draft(work: Work) -> VersionDraft:
    base = work.version(1)
    draft = VersionDraftFactory().derive(
        base, ElementChanges(body=NEW_BODY), VersionOriginKind.REGENERATION, "もっと驚きを"
    )
    return draft.with_rendered(an_asset(AssetKind.COMPOSITE), an_asset(AssetKind.THUMBNAIL))


def _job(work: Work) -> GenerationJob:
    return GenerationJob.create_regeneration(
        JobKind.TEXT_REGENERATION,
        a_settings(work.medium),
        work.id,
        work.version(1).version_id,
        (ElementKind.BODY,),
        FIXED_NOW,
    )


def _setup(
    works: InMemoryWorkRepository,
) -> tuple[InMemoryGenerationJobRepository, Work, GenerationJob]:
    jobs = InMemoryGenerationJobRepository()
    work = a_work()
    works.save(work)
    job = _job(work)
    jobs.save(job)
    return jobs, work, job


class Test成功:
    async def test_新しいバージョンを追加してジョブを完了にする(self) -> None:
        works = InMemoryWorkRepository()
        jobs, work, job = _setup(works)
        workflow = FakeWorkflow(jobs, draft=_draft(work))

        await RunGenerationJob(jobs, works, workflow, FakeClock()).execute(job.id)

        done = jobs.find_by_id(job.id)
        assert done is not None
        assert done.status is JobStatus.SUCCEEDED
        saved = works.find_by_id(work.id)
        assert saved is not None
        assert [v.number for v in saved.versions] == [1, 2]
        assert saved.latest_version.version_id == done.result_version_id
        assert saved.latest_version.parent_number == 1
        assert saved.latest_version.article.body == NEW_BODY

    async def test_元のバージョンは変わらない(self) -> None:
        works = InMemoryWorkRepository()
        jobs, work, job = _setup(works)
        workflow = FakeWorkflow(jobs, draft=_draft(work))

        await RunGenerationJob(jobs, works, workflow, FakeClock()).execute(job.id)

        saved = works.find_by_id(work.id)
        assert saved is not None
        assert saved.version(1) == work.version(1)


class Test失敗:
    async def test_保存に失敗しても作品は削除しない(self) -> None:
        works = InMemoryWorkRepository()
        jobs, work, job = _setup(works)
        workflow = FakeWorkflow(jobs, draft=_draft(work))
        failing = FailingSaveWorkRepository()
        failing._works = works._works  # 既存の作品を持たせたまま、保存だけ失敗させる

        await RunGenerationJob(jobs, failing, workflow, FakeClock()).execute(job.id)

        failed = jobs.find_by_id(job.id)
        assert failed is not None
        assert failed.status is JobStatus.FAILED
        assert failed.failure is not None
        assert failed.failure.step is not None
        assert failing.find_by_id(work.id) is not None

    async def test_対象の作品が消えていれば失敗にする(self) -> None:
        works = InMemoryWorkRepository()
        jobs, work, job = _setup(works)
        workflow = FakeWorkflow(jobs, draft=_draft(work))
        works.delete(work.id)

        await RunGenerationJob(jobs, works, workflow, FakeClock()).execute(job.id)

        failed = jobs.find_by_id(job.id)
        assert failed is not None
        assert failed.status is JobStatus.FAILED
        assert works.find_by_id(work.id) is None

    async def test_元バージョンの識別子が見つからなければ失敗にする(self) -> None:
        works = InMemoryWorkRepository()
        jobs, work, _ = _setup(works)
        other = GenerationJob.create_regeneration(
            JobKind.TEXT_REGENERATION,
            a_settings(work.medium),
            work.id,
            uuid4(),
            (ElementKind.BODY,),
            FIXED_NOW,
        )
        jobs.save(other)
        workflow = FakeWorkflow(jobs, draft=_draft(work))

        await RunGenerationJob(jobs, works, workflow, FakeClock()).execute(other.id)

        failed = jobs.find_by_id(other.id)
        assert failed is not None
        assert failed.status is JobStatus.FAILED
