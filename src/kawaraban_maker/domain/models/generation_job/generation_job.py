"""生成ジョブ（集約ルート）."""

from collections.abc import Iterable
from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from kawaraban_maker.domain.exceptions import (
    DomainError,
    InvalidJobTransitionError,
)
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.job_invariants import (
    validate_state,
    validate_targets,
)
from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStatus, JobStep
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from kawaraban_maker.domain.models.shared.generation_settings import GenerationSettings
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.review_result import ReviewResult, ReviewVerdict

# 次の動作を判断できる工程の名前（例外のメッセージ用）
_DECISION_STEP_NAMES = {JobStep.REVIEWING: "歴史考証", JobStep.TYPESETTING: "組版"}


class NextAction(Enum):
    """考証後の次の動作."""

    PROCEED_TO_TYPESET = "proceed_to_typeset"  # 組版へ進む
    PROCEED_TO_SAVE = "proceed_to_save"  # 保存へ進む（組版後）
    REVISE = "revise"  # 対象箇所を修正して再考証
    FAIL = "fail"  # 失敗理由を表示して終了


class GenerationJob:
    """生成ジョブ. 新規生成または部分再生成の1回の実行を表す集約ルート.

    作品集約は識別子でだけ参照する。属性は読み取り専用で、状態は意図を表すメソッドでだけ変える。
    """

    def __init__(
        self,
        job_id: UUID,
        kind: JobKind,
        settings: GenerationSettings,
        created_at: datetime,
        *,
        work_id: UUID | None = None,
        base_version_id: UUID | None = None,
        target_elements: Iterable[ElementKind] = (),
        status: JobStatus = JobStatus.QUEUED,
        current_step: JobStep | None = None,
        completed_steps: Iterable[JobStep] = (),
        revision_count: int = 0,
        failure: FailureReason | None = None,
        usages: Iterable[UsageRecord] = (),
        started_at: datetime | None = None,
        finished_at: datetime | None = None,
        result_version_id: UUID | None = None,
    ) -> None:
        targets = frozenset(target_elements)
        steps = tuple(completed_steps)
        validate_targets(kind, settings.medium, work_id, base_version_id, status, targets)
        validate_state(
            status=status,
            current_step=current_step,
            completed_steps=steps,
            revision_count=revision_count,
            work_id=work_id,
            failure=failure,
            started_at=started_at,
            finished_at=finished_at,
            result_version_id=result_version_id,
        )
        self._id = job_id
        self._kind = kind
        self._settings = settings
        self._created_at = created_at
        self._work_id = work_id
        self._base_version_id = base_version_id
        self._target_elements = targets
        self._status = status
        self._current_step = current_step
        self._completed_steps = steps
        self._revision_count = revision_count
        self._failure = failure
        self._usages = tuple(usages)
        self._started_at = started_at
        self._finished_at = finished_at
        self._result_version_id = result_version_id

    @classmethod
    def reconstruct(
        cls,
        job_id: UUID,
        kind: JobKind,
        settings: GenerationSettings,
        created_at: datetime,
        *,
        work_id: UUID | None = None,
        base_version_id: UUID | None = None,
        target_elements: Iterable[ElementKind] = (),
        status: JobStatus = JobStatus.QUEUED,
        current_step: JobStep | None = None,
        completed_steps: Iterable[JobStep] = (),
        revision_count: int = 0,
        failure: FailureReason | None = None,
        usages: Iterable[UsageRecord] = (),
        started_at: datetime | None = None,
        finished_at: datetime | None = None,
        result_version_id: UUID | None = None,
    ) -> "GenerationJob":
        """保存済みのジョブを組み立て直す（コンストラクタと同じ検証）."""
        return cls(
            job_id,
            kind,
            settings,
            created_at,
            work_id=work_id,
            base_version_id=base_version_id,
            target_elements=target_elements,
            status=status,
            current_step=current_step,
            completed_steps=completed_steps,
            revision_count=revision_count,
            failure=failure,
            usages=usages,
            started_at=started_at,
            finished_at=finished_at,
            result_version_id=result_version_id,
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, GenerationJob):
            return NotImplemented
        return self._id == other._id

    def __hash__(self) -> int:
        return hash(self._id)

    @classmethod
    def create_new_work(
        cls, settings: GenerationSettings, now: datetime, job_id: UUID | None = None
    ) -> "GenerationJob":
        """受付済みの新規生成のジョブを作る."""
        return cls(job_id or uuid4(), JobKind.NEW_WORK, settings, now)

    @classmethod
    def create_regeneration(
        cls,
        kind: JobKind,
        settings: GenerationSettings,
        work_id: UUID,
        base_version_id: UUID,
        target_elements: Iterable[ElementKind],
        now: datetime,
        job_id: UUID | None = None,
    ) -> "GenerationJob":
        """受付済みの部分再生成のジョブを作る.

        Raises:
            DomainError: 種類が部分再生成でない、対象が空、種類で再生成できない対象を含む場合.
            ElementNotInMediumError: 媒体仕様にない構成要素を対象にした場合.
        """
        if not kind.is_regeneration:
            raise DomainError("部分再生成の種類を指定してください")
        return cls(
            job_id or uuid4(),
            kind,
            settings,
            now,
            work_id=work_id,
            base_version_id=base_version_id,
            target_elements=target_elements,
        )

    @property
    def id(self) -> UUID:
        return self._id

    @property
    def kind(self) -> JobKind:
        return self._kind

    @property
    def settings(self) -> GenerationSettings:
        return self._settings

    @property
    def medium(self) -> Medium:
        return self._settings.medium

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def work_id(self) -> UUID | None:
        return self._work_id

    @property
    def base_version_id(self) -> UUID | None:
        return self._base_version_id

    @property
    def target_elements(self) -> frozenset[ElementKind]:
        return self._target_elements

    @property
    def status(self) -> JobStatus:
        return self._status

    @property
    def current_step(self) -> JobStep | None:
        return self._current_step

    @property
    def completed_steps(self) -> tuple[JobStep, ...]:
        return self._completed_steps

    @property
    def revision_count(self) -> int:
        return self._revision_count

    @property
    def failure(self) -> FailureReason | None:
        return self._failure

    @property
    def usages(self) -> tuple[UsageRecord, ...]:
        return self._usages

    @property
    def started_at(self) -> datetime | None:
        return self._started_at

    @property
    def finished_at(self) -> datetime | None:
        return self._finished_at

    @property
    def result_version_id(self) -> UUID | None:
        return self._result_version_id

    def _ensure_status(self, operation: str, *allowed: JobStatus) -> None:
        if self._status not in allowed:
            raise InvalidJobTransitionError(
                f"状態が {self._status.value} のジョブでは{operation}はできません"
            )

    def start(self, now: datetime) -> None:
        """受付済みのジョブを実行中にする."""
        self._ensure_status("開始", JobStatus.QUEUED)
        self._status = JobStatus.RUNNING
        self._started_at = now

    def enter_step(self, step: JobStep) -> None:
        """実行中の工程を記録する（FR-602）. 直前の工程は完了した工程に記録する.

        キャンセル要求済みのジョブは新しい工程に進めない（保存工程の前にキャンセルを確認する）。
        歴史考証・修正は自動修正で繰り返すため、完了した工程に再び進んでもよい（記録は重複させない）。

        Raises:
            InvalidJobTransitionError: 実行中でない場合.
        """
        self._ensure_status("工程の開始", JobStatus.RUNNING)
        self._complete_current_step()
        self._current_step = step

    def record_usage(self, usage: UsageRecord) -> None:
        """AIの利用量を記録する（NFR-18）. キャンセル要求後の呼び出しぶんも記録する."""
        self._ensure_status("利用量の記録", JobStatus.RUNNING, JobStatus.CANCEL_REQUESTED)
        self._usages = (*self._usages, usage)

    def decide_after_review(
        self, result: ReviewResult, score_threshold: int, max_revisions: int
    ) -> NextAction:
        """考証結果から次の動作を決める（functional-design.md 5.3節）.

        要修正で自動修正の回数が上限未満なら回数を1増やして修正を返す。上限に達していれば
        失敗を返す（TBD-10）。失敗を返しても状態は変えず、失敗理由を決めて fail を呼ぶのは
        ワークフローの責務とする。

        Args:
            result: 歴史考証の結果.
            score_threshold: 改善項目の平均点の合格しきい値（設定 review_score_threshold）.
            max_revisions: 自動修正の上限（設定 generation.max_revisions）.

        Raises:
            InvalidJobTransitionError: 実行中で歴史考証の工程にいない場合.
            ValueError: 上限が負、またはしきい値が0〜100の範囲外の場合.
        """
        self._ensure_deciding("考証後の判断", JobStep.REVIEWING, max_revisions)
        verdict = result.verdict(score_threshold)
        if verdict is ReviewVerdict.PASS:
            return NextAction.PROCEED_TO_TYPESET
        if verdict is ReviewVerdict.UNFIXABLE:
            return NextAction.FAIL
        return self._revise_within(max_revisions)

    def decide_after_typeset(self, needs_shortening: bool, max_revisions: int) -> NextAction:
        """組版の結果から次の動作を決める（functional-design.md 6.3節）.

        下限の文字サイズでも収まらず短縮が必要なら、考証後の修正と同じ回数・上限で
        修正（記者による短縮）を返す。上限に達していれば失敗を返し、状態は変えない。

        Args:
            needs_shortening: 組版で文章の短縮が必要と判断されたか.
            max_revisions: 自動修正の上限（設定 generation.max_revisions）.

        Raises:
            InvalidJobTransitionError: 実行中で組版の工程にいない場合.
            ValueError: 上限が負の場合.
        """
        self._ensure_deciding("組版後の判断", JobStep.TYPESETTING, max_revisions)
        if not needs_shortening:
            return NextAction.PROCEED_TO_SAVE
        return self._revise_within(max_revisions)

    def _ensure_deciding(self, operation: str, step: JobStep, max_revisions: int) -> None:
        self._ensure_status(operation, JobStatus.RUNNING)
        if self._current_step is not step:
            name = _DECISION_STEP_NAMES[step]
            raise InvalidJobTransitionError(f"{operation}は{name}の工程でだけできます")
        if max_revisions < 0:
            raise ValueError("自動修正の上限は0以上で指定してください")

    def _revise_within(self, max_revisions: int) -> NextAction:
        """自動修正の回数が上限未満なら回数を1増やして修正、上限なら失敗を返す."""
        if self._revision_count >= max_revisions:
            return NextAction.FAIL
        self._revision_count += 1
        return NextAction.REVISE

    def request_cancel(self) -> None:
        """実行中のジョブにキャンセルを要求する（P1）."""
        self._ensure_status("キャンセルの要求", JobStatus.RUNNING)
        self._status = JobStatus.CANCEL_REQUESTED

    def confirm_cancelled(self, now: datetime) -> None:
        """工程の区切りで停止したことを確認し、キャンセル済みにする（P1）."""
        self._ensure_status("キャンセルの確認", JobStatus.CANCEL_REQUESTED)
        self._current_step = None
        self._status = JobStatus.CANCELLED
        self._finished_at = now

    def succeed(self, work_id: UUID, version_id: UUID, now: datetime) -> None:
        """バージョンを保存したジョブを完了にする.

        現在の工程が保存工程かは検証しない（工程の順序はワークフローが決める）。

        Raises:
            InvalidJobTransitionError: 実行中でない場合（キャンセル要求済みは保存しない）.
            DomainError: 部分再生成で対象作品と異なる作品を指定した場合.
        """
        self._ensure_status("完了", JobStatus.RUNNING)
        if self._kind.is_regeneration and work_id != self._work_id:
            raise DomainError("部分再生成のジョブは対象作品にだけ保存できます")
        self._complete_current_step()
        self._status = JobStatus.SUCCEEDED
        self._work_id = work_id
        self._result_version_id = version_id
        self._finished_at = now

    def fail(self, reason: FailureReason, now: datetime) -> None:
        """進行中のジョブを失敗にする. 作品は保存しない（FR-605）."""
        self._ensure_status(
            "失敗の記録", JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.CANCEL_REQUESTED
        )
        self._current_step = None
        self._status = JobStatus.FAILED
        self._failure = reason
        self._finished_at = now

    def _complete_current_step(self) -> None:
        step = self._current_step
        if step is not None and step not in self._completed_steps:
            self._completed_steps = (*self._completed_steps, step)
        self._current_step = None
