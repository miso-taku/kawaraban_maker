"""UC-02 生成ジョブを実行する（バックグラウンド）."""

import asyncio
import logging
from uuid import UUID

from kawaraban_maker.application.errors import WorkNotFoundError
from kawaraban_maker.application.ports.agent_result import AIServiceError
from kawaraban_maker.application.ports.clock import Clock
from kawaraban_maker.application.ports.generation_workflow import (
    GenerationFailedError,
    GenerationWorkflow,
)
from kawaraban_maker.application.ports.typesetter import TypesettingError
from kawaraban_maker.domain.exceptions import EventNotIdentifiedError, InsufficientSourcesError
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobStatus, JobStep
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from kawaraban_maker.domain.repositories.work_repository import WorkRepository

logger = logging.getLogger(__name__)


def _required(value: UUID | None) -> UUID:
    if value is None:
        raise ValueError("部分再生成のジョブには作品が必要です")
    return value


EVENT_NOT_IDENTIFIED_MESSAGE = (
    "入力された出来事を資料で確認できませんでした。名称を変えてお試しください"
)
INSUFFICIENT_SOURCES_MESSAGE = "出来事を裏付ける資料が見つかりませんでした"
TYPESETTING_FAILED_MESSAGE = "完成画像を作れませんでした"
SAVE_FAILED_MESSAGE = "作品を保存できませんでした"
UNEXPECTED_ERROR_MESSAGE = "予期しないエラーが発生しました"


class RunGenerationJob:
    """受付済みのジョブを実行し、成功なら作品と初回バージョンを保存する.

    失敗は利用者向けの失敗理由にしてジョブに記録する（内部情報はログにだけ出す）。
    """

    def __init__(
        self,
        jobs: GenerationJobRepository,
        works: WorkRepository,
        workflow: GenerationWorkflow,
        clock: Clock,
    ) -> None:
        self._jobs = jobs
        self._works = works
        self._workflow = workflow
        self._clock = clock

    async def execute(self, job_id: UUID) -> None:
        """ジョブを実行する. 例外は送出しない（取り消しの `CancelledError` を除く）.

        失敗はジョブに記録する。記録もできなければログに出し、次回起動時の
        中断ジョブ整理に任せる。

        取り消されたジョブは実行中のまま残り、次回起動時の中断ジョブ整理で失敗になる。
        保存工程は取り消しから守り、作品だけが残る状態を作らない。
        """
        job = self._jobs.find_by_id(job_id)
        if job is None or job.status is not JobStatus.QUEUED:
            logger.warning("受付済みでないジョブは実行しません: %s", job_id)
            return
        try:
            job.start(self._clock.now())
            self._jobs.save(job)
            draft = await self._workflow.run(job)
        except Exception as error:
            self._record_failure(job, self._reason(job, error))
            return
        await asyncio.shield(self._save(job, draft))

    async def _save(self, job: GenerationJob, draft: VersionDraft) -> None:
        work: Work | None = None
        created = not job.kind.is_regeneration
        try:
            job.enter_step(JobStep.SAVING)
            self._jobs.save(job)
            work, version_id = self._store(job, draft)
            job.succeed(work.id, version_id, self._clock.now())
            self._jobs.save(job)
        except Exception:
            logger.exception("生成ジョブ %s の結果を保存できませんでした", job.id)
            if work is not None and created:
                self._discard(work)
            current = self._jobs.find_by_id(job.id) or job
            self._record_failure(
                current, FailureReason(JobStep.SAVING, SAVE_FAILED_MESSAGE, retryable=True)
            )

    def _store(self, job: GenerationJob, draft: VersionDraft) -> tuple[Work, UUID]:
        """新規生成は作品を作り、部分再生成は既存の作品に新しいバージョンを追加して保存する."""
        if not job.kind.is_regeneration:
            work = Work.create_from_first_version(
                job.settings.event_query, draft, self._clock.now()
            )
            self._works.save(work)
            return work, work.latest_version.version_id
        existing = self._works.find_by_id(_required(job.work_id))
        if existing is None:
            raise WorkNotFoundError("再生成の対象の作品が見つかりません")
        base = existing.version_by_id(_required(job.base_version_id))
        version = existing.add_version(base.number, draft, self._clock.now())
        self._works.save(existing)
        return existing, version.version_id

    def _discard(self, work: Work) -> None:
        """完了を記録できなかったジョブの作品を消す（FR-605: 失敗時は作品を残さない）."""
        try:
            self._works.delete(work.id)
        except Exception:
            logger.exception("保存した作品 %s を削除できず、作品が残っています", work.id)

    def _record_failure(self, job: GenerationJob, reason: FailureReason) -> None:
        try:
            job.fail(reason, self._clock.now())
            self._jobs.save(job)
        except Exception:
            logger.exception("生成ジョブ %s の失敗を記録できません", job.id)

    @staticmethod
    def _reason(job: GenerationJob, error: Exception) -> FailureReason:
        step = job.current_step
        if isinstance(error, GenerationFailedError):
            return error.reason
        if isinstance(error, EventNotIdentifiedError):
            return FailureReason(step, EVENT_NOT_IDENTIFIED_MESSAGE, retryable=False)
        if isinstance(error, InsufficientSourcesError):
            return FailureReason(step, INSUFFICIENT_SOURCES_MESSAGE, retryable=False)
        if isinstance(error, AIServiceError):
            logger.warning("生成ジョブ %s でAIサービスの異常: %s", job.id, error.message)
            return FailureReason(step, error.message, error.retryable)
        if isinstance(error, TypesettingError):
            logger.error("生成ジョブ %s の組版に失敗しました: %s", job.id, error)
            return FailureReason(step, TYPESETTING_FAILED_MESSAGE, retryable=True)
        logger.error("生成ジョブ %s で予期しないエラー", job.id, exc_info=error)
        return FailureReason(step, UNEXPECTED_ERROR_MESSAGE, retryable=True)
