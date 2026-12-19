"""生成ジョブ（集約ルート）のテスト."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest

from kawaraban_maker.domain.exceptions import (
    DomainError,
    ElementNotInMediumError,
    InvalidJobTransitionError,
)
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob, NextAction
from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStatus, JobStep
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.review_result import QualityItem
from tests.fakes.builders import (
    FIXED_NOW,
    a_failure_reason,
    a_finding,
    a_new_work_job,
    a_regeneration_job,
    a_review,
    a_running_job,
    a_settings,
    a_usage,
)


class TestCreateNewWork:
    def test_新規生成のジョブは受付済みで作られる(self) -> None:
        settings = a_settings()

        job = GenerationJob.create_new_work(settings, FIXED_NOW)

        assert job.kind is JobKind.NEW_WORK
        assert job.status is JobStatus.QUEUED
        assert job.settings == settings
        assert job.medium is Medium.KAWARABAN
        assert job.created_at == FIXED_NOW
        assert job.revision_count == 0
        assert job.current_step is None
        assert job.completed_steps == ()
        assert job.usages == ()
        assert job.started_at is None
        assert job.finished_at is None
        assert job.failure is None

    def test_新規生成のジョブは作品_元バージョン_対象の構成要素を持たない(self) -> None:
        job = a_new_work_job()

        assert job.work_id is None
        assert job.base_version_id is None
        assert job.result_version_id is None
        assert job.target_elements == frozenset()

    def test_識別子を指定できる_省略時は新しく振る(self) -> None:
        job_id = uuid4()

        assert GenerationJob.create_new_work(a_settings(), FIXED_NOW, job_id=job_id).id == job_id
        assert a_new_work_job().id != a_new_work_job().id

    def test_新規生成のジョブに元バージョンを持たせるとDomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="新規生成"):
            GenerationJob(
                uuid4(), JobKind.NEW_WORK, a_settings(), FIXED_NOW, base_version_id=uuid4()
            )

    def test_新規生成のジョブに対象の構成要素を持たせるとDomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="新規生成"):
            GenerationJob(
                uuid4(),
                JobKind.NEW_WORK,
                a_settings(),
                FIXED_NOW,
                target_elements=[ElementKind.BODY],
            )

    def test_完了前の新規生成のジョブに作品を持たせるとDomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="新規生成"):
            GenerationJob(uuid4(), JobKind.NEW_WORK, a_settings(), FIXED_NOW, work_id=uuid4())


class TestCreateRegeneration:
    def test_部分再生成のジョブは作品_元バージョン_対象の構成要素を持つ(self) -> None:
        work_id, base_version_id = uuid4(), uuid4()

        job = GenerationJob.create_regeneration(
            JobKind.TEXT_REGENERATION,
            a_settings(),
            work_id,
            base_version_id,
            [ElementKind.HEADLINE, ElementKind.BODY],
            FIXED_NOW,
        )

        assert job.status is JobStatus.QUEUED
        assert job.work_id == work_id
        assert job.base_version_id == base_version_id
        assert job.target_elements == {ElementKind.HEADLINE, ElementKind.BODY}

    def test_新規生成の種類では部分再生成のジョブを作れない(self) -> None:
        with pytest.raises(DomainError, match="部分再生成"):
            a_regeneration_job(kind=JobKind.NEW_WORK)

    def test_対象の構成要素が空の場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="対象の構成要素"):
            a_regeneration_job(targets=())

    @pytest.mark.parametrize(
        ("kind", "target"),
        [
            (JobKind.TEXT_REGENERATION, ElementKind.BACKGROUND),
            (JobKind.TEXT_REGENERATION, ElementKind.PUBLISHER),
            (JobKind.IMAGE_REGENERATION, ElementKind.BODY),
            (JobKind.IMAGE_REGENERATION, ElementKind.ISSUE_DATE),
        ],
    )
    def test_種類で再生成できない構成要素を対象にするとDomainErrorになる(
        self, kind: JobKind, target: ElementKind
    ) -> None:
        with pytest.raises(DomainError, match="再生成できない"):
            a_regeneration_job(kind=kind, targets=(target,))

    @pytest.mark.parametrize(
        ("kind", "target"),
        [
            (JobKind.TEXT_REGENERATION, ElementKind.HEADLINE),
            (JobKind.IMAGE_REGENERATION, ElementKind.ILLUSTRATION),
        ],
    )
    def test_立て札の見出し_挿絵を対象にするとElementNotInMediumErrorになる(
        self, kind: JobKind, target: ElementKind
    ) -> None:
        with pytest.raises(ElementNotInMediumError):
            a_regeneration_job(kind=kind, targets=(target,), medium=Medium.TATEFUDA)

    def test_立て札の背景は再生成できる(self) -> None:
        job = a_regeneration_job(
            kind=JobKind.IMAGE_REGENERATION,
            targets=(ElementKind.BACKGROUND,),
            medium=Medium.TATEFUDA,
        )

        assert job.target_elements == {ElementKind.BACKGROUND}

    @pytest.mark.parametrize("missing", ["work_id", "base_version_id"])
    def test_作品または元バージョンがない部分再生成のジョブはDomainErrorになる(
        self, missing: str
    ) -> None:
        ids: dict[str, Any] = {"work_id": uuid4(), "base_version_id": uuid4(), missing: None}

        with pytest.raises(DomainError, match="作品と元バージョン"):
            GenerationJob(
                uuid4(),
                JobKind.TEXT_REGENERATION,
                a_settings(),
                FIXED_NOW,
                target_elements=[ElementKind.BODY],
                **ids,
            )


def _reconstruct(**overrides: object) -> GenerationJob:
    """新規生成のジョブを、指定した属性で復元する（既定は受付済み）."""
    fields: dict[str, object] = {
        "job_id": uuid4(),
        "kind": JobKind.NEW_WORK,
        "settings": a_settings(),
        "created_at": FIXED_NOW,
    }
    fields.update(overrides)
    return GenerationJob.reconstruct(**fields)  # type: ignore[arg-type]


LATER = FIXED_NOW + timedelta(minutes=5)


class TestReconstruct:
    def test_各状態の正しいジョブを復元できる(self) -> None:
        running = _reconstruct(
            status=JobStatus.RUNNING,
            started_at=FIXED_NOW,
            current_step=JobStep.WRITING,
            completed_steps=[JobStep.RESEARCHING, JobStep.PLANNING],
            revision_count=1,
            usages=[a_usage()],
        )
        succeeded = _reconstruct(
            status=JobStatus.SUCCEEDED,
            started_at=FIXED_NOW,
            finished_at=LATER,
            work_id=uuid4(),
            result_version_id=uuid4(),
        )
        failed_before_start = _reconstruct(
            status=JobStatus.FAILED, finished_at=LATER, failure=a_failure_reason(None)
        )
        cancelled = _reconstruct(
            status=JobStatus.CANCELLED, started_at=FIXED_NOW, finished_at=LATER
        )

        assert running.completed_steps == (JobStep.RESEARCHING, JobStep.PLANNING)
        assert running.usages == (a_usage(),)
        assert succeeded.result_version_id is not None
        assert failed_before_start.failure == a_failure_reason(None)
        assert cancelled.status is JobStatus.CANCELLED

    def test_自動修正の回数が負の場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="自動修正の回数"):
            _reconstruct(revision_count=-1)

    @pytest.mark.parametrize(
        "overrides",
        [
            {"started_at": FIXED_NOW},
            {"current_step": JobStep.RESEARCHING},
            {"completed_steps": [JobStep.RESEARCHING]},
        ],
    )
    def test_受付済みのジョブは開始日時_工程を持たない(self, overrides: dict[str, object]) -> None:
        with pytest.raises(DomainError, match="受付済み"):
            _reconstruct(**overrides)

    @pytest.mark.parametrize(
        "status", [JobStatus.RUNNING, JobStatus.CANCEL_REQUESTED, JobStatus.CANCELLED]
    )
    def test_開始したジョブに開始日時がない場合DomainErrorになる(self, status: JobStatus) -> None:
        finished_at = LATER if status.is_finished else None

        with pytest.raises(DomainError, match="開始日時"):
            _reconstruct(status=status, finished_at=finished_at)

    def test_終了したジョブに終了日時がない場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="終了日時"):
            _reconstruct(status=JobStatus.CANCELLED, started_at=FIXED_NOW)

    def test_終了していないジョブに終了日時がある場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="終了日時"):
            _reconstruct(status=JobStatus.RUNNING, started_at=FIXED_NOW, finished_at=LATER)

    def test_終了したジョブは現在の工程を持たない(self) -> None:
        with pytest.raises(DomainError, match="現在の工程"):
            _reconstruct(
                status=JobStatus.CANCELLED,
                started_at=FIXED_NOW,
                finished_at=LATER,
                current_step=JobStep.WRITING,
            )

    def test_完了したジョブに結果のバージョンがない場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="結果のバージョン"):
            _reconstruct(
                status=JobStatus.SUCCEEDED, started_at=FIXED_NOW, finished_at=LATER, work_id=uuid4()
            )

    def test_完了したジョブに作品がない場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="作品"):
            _reconstruct(
                status=JobStatus.SUCCEEDED,
                started_at=FIXED_NOW,
                finished_at=LATER,
                result_version_id=uuid4(),
            )

    def test_完了していないジョブに結果のバージョンがある場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="結果のバージョン"):
            _reconstruct(
                status=JobStatus.FAILED,
                finished_at=LATER,
                failure=a_failure_reason(),
                result_version_id=uuid4(),
            )

    def test_失敗したジョブに失敗理由がない場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="失敗理由"):
            _reconstruct(status=JobStatus.FAILED, finished_at=LATER)

    def test_失敗していないジョブに失敗理由がある場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="失敗理由"):
            _reconstruct(status=JobStatus.RUNNING, started_at=FIXED_NOW, failure=a_failure_reason())

    def test_完了した工程が重複する場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="完了した工程"):
            _reconstruct(
                status=JobStatus.RUNNING,
                started_at=FIXED_NOW,
                completed_steps=[JobStep.REVIEWING, JobStep.REVIEWING],
            )

    def test_部分再生成の対象の検証も行う(self) -> None:
        with pytest.raises(ElementNotInMediumError):
            _reconstruct(
                kind=JobKind.IMAGE_REGENERATION,
                settings=a_settings(Medium.TATEFUDA),
                work_id=uuid4(),
                base_version_id=uuid4(),
                target_elements=[ElementKind.ILLUSTRATION],
            )


class TestIdentityAndReadOnly:
    def test_同じ識別子のジョブは状態が違っても等しい(self) -> None:
        job_id = uuid4()
        queued = _reconstruct(job_id=job_id)
        running = _reconstruct(job_id=job_id, status=JobStatus.RUNNING, started_at=FIXED_NOW)

        assert queued == running
        assert hash(queued) == hash(running)

    def test_識別子が異なるジョブは等しくない(self) -> None:
        assert a_new_work_job() != a_new_work_job()

    def test_ジョブ以外とは等しくない(self) -> None:
        assert a_new_work_job() != "job"

    @pytest.mark.parametrize("attribute", ["status", "revision_count", "work_id", "id"])
    def test_属性に代入できない(self, attribute: str) -> None:
        job = a_new_work_job()

        with pytest.raises(AttributeError):
            setattr(job, attribute, None)

    def test_渡したコレクションを変更してもジョブは変わらない(self) -> None:
        steps = [JobStep.RESEARCHING]
        usages = [a_usage()]
        targets = [ElementKind.BODY]
        job = _reconstruct(
            kind=JobKind.TEXT_REGENERATION,
            work_id=uuid4(),
            base_version_id=uuid4(),
            target_elements=targets,
            status=JobStatus.RUNNING,
            started_at=FIXED_NOW,
            completed_steps=steps,
            usages=usages,
        )

        steps.append(JobStep.PLANNING)
        usages.clear()
        targets.append(ElementKind.TITLE)

        assert job.completed_steps == (JobStep.RESEARCHING,)
        assert job.usages == (a_usage(),)
        assert job.target_elements == {ElementKind.BODY}


class TestStart:
    def test_受付済みのジョブを開始すると実行中になり開始日時を記録する(self) -> None:
        job = a_new_work_job()

        job.start(LATER)

        assert job.status is JobStatus.RUNNING
        assert job.started_at == LATER

    def test_実行中のジョブは再度開始できない(self) -> None:
        job = a_running_job()

        with pytest.raises(InvalidJobTransitionError):
            job.start(LATER)

        assert job.started_at == FIXED_NOW


class TestEnterStep:
    def test_最初の工程に進むと現在の工程になる(self) -> None:
        job = a_running_job()

        job.enter_step(JobStep.RESEARCHING)

        assert job.current_step is JobStep.RESEARCHING
        assert job.completed_steps == ()

    def test_次の工程に進むと直前の工程が完了した工程に記録される(self) -> None:
        job = a_running_job(JobStep.RESEARCHING)

        job.enter_step(JobStep.PLANNING)
        job.enter_step(JobStep.WRITING)

        assert job.current_step is JobStep.WRITING
        assert job.completed_steps == (JobStep.RESEARCHING, JobStep.PLANNING)

    def test_自動修正で繰り返した工程は完了した工程に重複して記録しない(self) -> None:
        job = a_running_job(JobStep.REVIEWING)

        job.enter_step(JobStep.REVISING)
        job.enter_step(JobStep.REVIEWING)
        job.enter_step(JobStep.REVISING)

        assert job.completed_steps == (JobStep.REVIEWING, JobStep.REVISING)

    def test_受付済みのジョブは工程に進めない(self) -> None:
        job = a_new_work_job()

        with pytest.raises(InvalidJobTransitionError):
            job.enter_step(JobStep.RESEARCHING)

        assert job.current_step is None

    def test_キャンセル要求済みのジョブは新しい工程に進めない(self) -> None:
        job = a_running_job(JobStep.TYPESETTING)
        job.request_cancel()

        with pytest.raises(InvalidJobTransitionError):
            job.enter_step(JobStep.SAVING)

        assert job.current_step is JobStep.TYPESETTING


class TestRecordUsage:
    def test_実行中のジョブに利用量を順に記録する(self) -> None:
        job = a_running_job(JobStep.WRITING)
        first, second = a_usage(JobStep.WRITING), a_usage(JobStep.ILLUSTRATING)

        job.record_usage(first)
        job.record_usage(second)

        assert job.usages == (first, second)

    def test_キャンセル要求済みのジョブにも利用量を記録できる(self) -> None:
        job = a_running_job(JobStep.WRITING)
        job.request_cancel()

        job.record_usage(a_usage())

        assert job.usages == (a_usage(),)

    def test_受付済みのジョブには利用量を記録できない(self) -> None:
        job = a_new_work_job()

        with pytest.raises(InvalidJobTransitionError):
            job.record_usage(a_usage())

        assert job.usages == ()


class TestSucceed:
    def test_完了すると作品と結果のバージョンを記録し現在の工程を完了にする(self) -> None:
        job = a_running_job(JobStep.SAVING)
        work_id, version_id = uuid4(), uuid4()

        job.succeed(work_id, version_id, LATER)

        assert job.status is JobStatus.SUCCEEDED
        assert job.work_id == work_id
        assert job.result_version_id == version_id
        assert job.finished_at == LATER
        assert job.current_step is None
        assert job.completed_steps[-1] is JobStep.SAVING

    def test_部分再生成のジョブは対象作品で完了できる(self) -> None:
        work_id = uuid4()
        job = a_regeneration_job(work_id=work_id)
        job.start(FIXED_NOW)

        job.succeed(work_id, uuid4(), LATER)

        assert job.status is JobStatus.SUCCEEDED

    def test_部分再生成のジョブは対象と異なる作品で完了できない(self) -> None:
        job = a_regeneration_job()
        job.start(FIXED_NOW)

        with pytest.raises(DomainError, match="対象作品"):
            job.succeed(uuid4(), uuid4(), LATER)

        assert job.status is JobStatus.RUNNING
        assert job.result_version_id is None

    def test_キャンセル要求済みのジョブは完了できない(self) -> None:
        job = a_running_job(JobStep.TYPESETTING)
        job.request_cancel()

        with pytest.raises(InvalidJobTransitionError):
            job.succeed(uuid4(), uuid4(), LATER)

        assert job.status is JobStatus.CANCEL_REQUESTED


class TestFail:
    @pytest.mark.parametrize(
        "prepare",
        [
            lambda: a_new_work_job(),
            lambda: a_running_job(JobStep.WRITING),
            lambda: _cancel_requested(),
        ],
        ids=["受付済み", "実行中", "キャンセル要求済み"],
    )
    def test_進行中のジョブは失敗にでき_失敗理由を記録し現在の工程を消す(
        self, prepare: Callable[[], GenerationJob]
    ) -> None:
        job = prepare()

        job.fail(a_failure_reason(), LATER)

        assert job.status is JobStatus.FAILED
        assert job.failure == a_failure_reason()
        assert job.finished_at == LATER
        assert job.current_step is None
        assert job.result_version_id is None


class TestCancel:
    def test_実行中のジョブにキャンセルを要求できる(self) -> None:
        job = a_running_job(JobStep.WRITING)

        job.request_cancel()

        assert job.status is JobStatus.CANCEL_REQUESTED
        assert job.current_step is JobStep.WRITING

    def test_キャンセル要求済みのジョブの停止を確認するとキャンセル済みになる(self) -> None:
        job = _cancel_requested()

        job.confirm_cancelled(LATER)

        assert job.status is JobStatus.CANCELLED
        assert job.finished_at == LATER
        assert job.current_step is None
        assert job.result_version_id is None


def _cancel_requested() -> GenerationJob:
    job = a_running_job(JobStep.WRITING)
    job.request_cancel()
    return job


def _job_in(status: JobStatus) -> GenerationJob:
    """指定した状態の新規生成のジョブを、公開された操作だけで作る."""
    if status is JobStatus.QUEUED:
        return a_new_work_job()
    if status is JobStatus.CANCEL_REQUESTED:
        return _cancel_requested()
    job = a_running_job(JobStep.REVIEWING)
    if status is JobStatus.SUCCEEDED:
        job.succeed(uuid4(), uuid4(), LATER)
    elif status is JobStatus.FAILED:
        job.fail(a_failure_reason(), LATER)
    elif status is JobStatus.CANCELLED:
        job.request_cancel()
        job.confirm_cancelled(LATER)
    return job


_OPERATIONS: dict[str, Callable[[GenerationJob], object]] = {
    "start": lambda job: job.start(LATER),
    "enter_step": lambda job: job.enter_step(JobStep.TYPESETTING),
    "record_usage": lambda job: job.record_usage(a_usage()),
    "decide_after_review": lambda job: job.decide_after_review(a_review(), 60, 3),
    "request_cancel": lambda job: job.request_cancel(),
    "confirm_cancelled": lambda job: job.confirm_cancelled(LATER),
    "succeed": lambda job: job.succeed(uuid4(), uuid4(), LATER),
    "fail": lambda job: job.fail(a_failure_reason(), LATER),
}

_ALLOWED: dict[str, set[JobStatus]] = {
    "start": {JobStatus.QUEUED},
    "enter_step": {JobStatus.RUNNING},
    "record_usage": {JobStatus.RUNNING, JobStatus.CANCEL_REQUESTED},
    "decide_after_review": {JobStatus.RUNNING},
    "request_cancel": {JobStatus.RUNNING},
    "confirm_cancelled": {JobStatus.CANCEL_REQUESTED},
    "succeed": {JobStatus.RUNNING},
    "fail": {JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.CANCEL_REQUESTED},
}


def _snapshot(job: GenerationJob) -> tuple[object, ...]:
    return (
        job.status,
        job.current_step,
        job.completed_steps,
        job.revision_count,
        job.usages,
        job.failure,
        job.started_at,
        job.finished_at,
        job.work_id,
        job.result_version_id,
    )


@pytest.mark.parametrize("status", list(JobStatus), ids=lambda s: s.value)
@pytest.mark.parametrize("operation", list(_OPERATIONS))
def test_状態遷移表にない操作はInvalidJobTransitionErrorで状態は変わらない(
    status: JobStatus, operation: str
) -> None:
    job = _job_in(status)
    if status in _ALLOWED[operation]:
        _OPERATIONS[operation](job)  # 許可された操作は例外にならない
        return
    before = _snapshot(job)

    with pytest.raises(InvalidJobTransitionError):
        _OPERATIONS[operation](job)

    assert _snapshot(job) == before


_NEEDS_REVISION = a_review(scores={QualityItem.QA16_WRITING_STYLE: 30})
_UNFIXABLE = a_review(
    failed=(QualityItem.QA11_FACTUAL_CONSISTENCY,),
    findings=(a_finding(QualityItem.QA11_FACTUAL_CONSISTENCY, fixable=False),),
)


class TestDecideAfterReview:
    def test_合格なら組版へ進み自動修正の回数は変わらない(self) -> None:
        job = a_running_job(JobStep.REVIEWING)

        assert job.decide_after_review(a_review(), 60, 3) is NextAction.PROCEED_TO_TYPESET
        assert job.revision_count == 0

    def test_修正不能なら失敗を返し状態は変えない(self) -> None:
        job = a_running_job(JobStep.REVIEWING)

        assert job.decide_after_review(_UNFIXABLE, 60, 3) is NextAction.FAIL
        assert job.status is JobStatus.RUNNING
        assert job.revision_count == 0

    def test_要修正で上限未満なら自動修正の回数を1増やして修正する(self) -> None:
        job = a_running_job(JobStep.REVIEWING)

        assert job.decide_after_review(_NEEDS_REVISION, 60, 3) is NextAction.REVISE
        assert job.revision_count == 1

    def test_要修正で上限に達していれば失敗し回数は上限を超えない(self) -> None:
        job = a_running_job(JobStep.REVIEWING)
        for _ in range(2):
            assert job.decide_after_review(_NEEDS_REVISION, 60, 2) is NextAction.REVISE
            job.enter_step(JobStep.REVISING)
            job.enter_step(JobStep.REVIEWING)

        assert job.decide_after_review(_NEEDS_REVISION, 60, 2) is NextAction.FAIL
        assert job.revision_count == 2
        assert job.status is JobStatus.RUNNING

    def test_上限0なら要修正は最初から失敗になる(self) -> None:
        job = a_running_job(JobStep.REVIEWING)

        assert job.decide_after_review(_NEEDS_REVISION, 60, 0) is NextAction.FAIL
        assert job.revision_count == 0

    def test_しきい値を判定に使う(self) -> None:
        job = a_running_job(JobStep.REVIEWING)

        assert job.decide_after_review(_NEEDS_REVISION, 30, 3) is NextAction.PROCEED_TO_TYPESET

    def test_上限が負の場合ValueErrorになる(self) -> None:
        job = a_running_job(JobStep.REVIEWING)

        with pytest.raises(ValueError, match="上限"):
            job.decide_after_review(a_review(), 60, -1)

    @pytest.mark.parametrize("step", [None, JobStep.WRITING, JobStep.REVISING])
    def test_歴史考証の工程以外では呼べない(self, step: JobStep | None) -> None:
        job = a_running_job(step)

        with pytest.raises(InvalidJobTransitionError, match="歴史考証"):
            job.decide_after_review(_NEEDS_REVISION, 60, 3)

        assert job.revision_count == 0


class TestDecideAfterTypeset:
    def test_短縮が不要なら保存へ進み自動修正の回数は変わらない(self) -> None:
        job = a_running_job(JobStep.TYPESETTING)

        assert job.decide_after_typeset(False, 3) is NextAction.PROCEED_TO_SAVE
        assert job.revision_count == 0

    def test_短縮が必要で上限未満なら回数を1増やして修正する(self) -> None:
        job = a_running_job(JobStep.TYPESETTING)

        assert job.decide_after_typeset(True, 3) is NextAction.REVISE
        assert job.revision_count == 1

    def test_短縮が必要で上限に達していれば失敗し状態は変えない(self) -> None:
        job = a_running_job(JobStep.TYPESETTING)

        assert job.decide_after_typeset(True, 0) is NextAction.FAIL
        assert job.revision_count == 0
        assert job.status is JobStatus.RUNNING

    def test_考証後の修正と回数を共有する(self) -> None:
        job = a_running_job(JobStep.REVIEWING)
        assert job.decide_after_review(_NEEDS_REVISION, 60, 2) is NextAction.REVISE
        job.enter_step(JobStep.REVISING)
        job.enter_step(JobStep.REVIEWING)
        assert job.decide_after_review(a_review(), 60, 2) is NextAction.PROCEED_TO_TYPESET
        job.enter_step(JobStep.TYPESETTING)

        assert job.decide_after_typeset(True, 2) is NextAction.REVISE
        job.enter_step(JobStep.REVISING)
        job.enter_step(JobStep.TYPESETTING)
        assert job.decide_after_typeset(True, 2) is NextAction.FAIL
        assert job.revision_count == 2

    @pytest.mark.parametrize("step", [JobStep.REVIEWING, JobStep.SAVING, None])
    def test_組版の工程以外では判断できない(self, step: JobStep | None) -> None:
        job = a_running_job(step)

        with pytest.raises(InvalidJobTransitionError, match="組版"):
            job.decide_after_typeset(True, 3)

        assert job.revision_count == 0

    def test_実行中でなければ判断できない(self) -> None:
        job = a_running_job(JobStep.TYPESETTING)
        job.request_cancel()

        with pytest.raises(InvalidJobTransitionError):
            job.decide_after_typeset(False, 3)

    def test_上限が負ならValueError(self) -> None:
        with pytest.raises(ValueError, match="上限"):
            a_running_job(JobStep.TYPESETTING).decide_after_typeset(False, -1)
