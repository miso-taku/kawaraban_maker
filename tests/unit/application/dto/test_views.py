"""ジョブの表示内容（JobView）のテスト."""

from uuid import uuid4

from kawaraban_maker.application.dto.views import JobView
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from tests.fakes.builders import FIXED_NOW, a_failure_reason, a_new_work_job, a_running_job


def test_受付済みのジョブを表示内容にする() -> None:
    job = a_new_work_job()

    view = JobView.of(job, max_revisions=3)

    assert view.job_id == job.id
    assert view.kind == "new_work"
    assert view.status == "queued"
    assert view.current_step is None
    assert view.completed_steps == ()
    assert view.max_revisions == 3
    assert view.failure is None
    assert view.result is None


def test_実行中のジョブの工程を表示する() -> None:
    job = a_running_job(JobStep.PLANNING)
    job.enter_step(JobStep.WRITING)

    view = JobView.of(job, max_revisions=3)

    assert view.current_step == "writing"
    assert view.completed_steps == ("planning",)
    assert view.started_at == FIXED_NOW


def test_失敗したジョブの失敗理由を表示する() -> None:
    job = a_running_job(JobStep.RESEARCHING)
    job.fail(a_failure_reason(), FIXED_NOW)

    view = JobView.of(job, max_revisions=3)

    assert view.failure is not None
    assert view.failure.step == "researching"
    assert view.failure.retryable is False
    assert view.finished_at == FIXED_NOW


def test_完了したジョブの結果を表示する() -> None:
    job = a_running_job(JobStep.SAVING)
    work_id = uuid4()
    job.succeed(work_id, uuid4(), FIXED_NOW)

    view = JobView.of(job, max_revisions=3, version_number=1)

    assert view.result is not None
    assert view.result.work_id == work_id
    assert view.result.version_number == 1
