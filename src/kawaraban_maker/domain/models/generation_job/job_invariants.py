"""生成ジョブの不変条件の検証（GenerationJob のコンストラクタから使う）."""

from datetime import datetime
from uuid import UUID

from kawaraban_maker.domain.exceptions import DomainError, ElementNotInMediumError
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStatus, JobStep
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium, MediumSpec


def validate_targets(
    kind: JobKind,
    medium: Medium,
    work_id: UUID | None,
    base_version_id: UUID | None,
    status: JobStatus,
    targets: frozenset[ElementKind],
) -> None:
    """種類ごとの、作品・元バージョン・対象の構成要素の不変条件を検証する."""
    if not kind.is_regeneration:
        if base_version_id is not None or targets:
            raise DomainError("新規生成のジョブは元バージョン・対象の構成要素を持ちません")
        if work_id is not None and status is not JobStatus.SUCCEEDED:
            raise DomainError("新規生成のジョブは完了するまで作品を持ちません")
        return
    if work_id is None or base_version_id is None:
        raise DomainError("部分再生成のジョブには作品と元バージョンが必要です")
    if not targets:
        raise DomainError("部分再生成の対象の構成要素を1つ以上指定してください")
    if not targets <= kind.target_kinds:
        raise DomainError("この種類の部分再生成では再生成できない構成要素が含まれています")
    spec = MediumSpec.of(medium)
    if any(not spec.has(target) for target in targets):
        raise ElementNotInMediumError("媒体にない構成要素は再生成できません")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise DomainError(message)


def validate_state(
    *,
    status: JobStatus,
    current_step: JobStep | None,
    completed_steps: tuple[JobStep, ...],
    revision_count: int,
    work_id: UUID | None,
    failure: FailureReason | None,
    started_at: datetime | None,
    finished_at: datetime | None,
    result_version_id: UUID | None,
) -> None:
    """状態と属性の整合を検証する（日時の前後関係は検証しない）."""
    _require(revision_count >= 0, "自動修正の回数は0以上です")
    _require(len(set(completed_steps)) == len(completed_steps), "完了した工程が重複しています")
    if status is JobStatus.QUEUED:
        _require(
            started_at is None and current_step is None and not completed_steps,
            "受付済みのジョブは開始日時・工程を持ちません",
        )
    if status in (
        JobStatus.RUNNING,
        JobStatus.CANCEL_REQUESTED,
        JobStatus.SUCCEEDED,
        JobStatus.CANCELLED,
    ):
        _require(started_at is not None, "開始したジョブには開始日時が必要です")
    _require(
        status.is_finished == (finished_at is not None),
        "終了日時は終了したジョブだけが持ちます",
    )
    if status.is_finished:
        _require(current_step is None, "終了したジョブは現在の工程を持ちません")
    succeeded = status is JobStatus.SUCCEEDED
    _require(
        succeeded == (result_version_id is not None),
        "結果のバージョンは完了したジョブだけが持ちます",
    )
    if succeeded:
        _require(work_id is not None, "完了したジョブには作品が必要です")
    _require(
        (status is JobStatus.FAILED) == (failure is not None),
        "失敗理由は失敗したジョブだけが持ちます",
    )
