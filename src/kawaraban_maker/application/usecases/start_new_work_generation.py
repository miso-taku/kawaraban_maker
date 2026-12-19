"""UC-01 新規生成を開始する."""

import logging
from collections.abc import Callable, Mapping

from kawaraban_maker.application.dto.generation_requests import NewWorkRequest
from kawaraban_maker.application.dto.views import JobView
from kawaraban_maker.application.errors import FieldError, InvalidInputError
from kawaraban_maker.application.ports.clock import Clock
from kawaraban_maker.application.ports.job_launcher import JobLauncher
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.generation_settings import GenerationSettings
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from kawaraban_maker.domain.services.generation_concurrency_policy import (
    GenerationConcurrencyPolicy,
)

logger = logging.getLogger(__name__)

LAUNCH_FAILED_MESSAGE = "生成を開始できませんでした。もう一度お試しください"
INVALID_MEDIUM_MESSAGE = "媒体は瓦版（kawaraban）か立て札（tatefuda）を指定してください"


class StartNewWorkGeneration:
    """入力を検証し、受付済みの新規生成のジョブを保存してバックグラウンドで実行し始める.

    同期メソッドで、途中で他のリクエストが割り込まないことで二重起動を防ぐ
    （呼び出し側はイベントループ上で await を挟まずに呼ぶ）。
    """

    def __init__(
        self,
        jobs: GenerationJobRepository,
        launcher: JobLauncher,
        clock: Clock,
        model_names: Mapping[str, str],
        prompt_versions: Mapping[str, str],
        max_revisions: int,
        policy: GenerationConcurrencyPolicy | None = None,
    ) -> None:
        self._jobs = jobs
        self._launcher = launcher
        self._clock = clock
        self._model_names = dict(model_names)
        self._prompt_versions = dict(prompt_versions)
        self._max_revisions = max_revisions
        self._policy = policy or GenerationConcurrencyPolicy()

    def execute(self, request: NewWorkRequest) -> JobView:
        """ジョブを受け付ける.

        Raises:
            InvalidInputError: 入力が不正な場合（ジョブは作らない）.
            GenerationAlreadyRunningError: 進行中のジョブがある場合.
            LauncherClosedError など: ジョブを実行し始められない場合（ジョブは失敗として記録する）.
        """
        settings = self._settings(request)
        self._policy.ensure_can_start(self._jobs.find_active())
        job = GenerationJob.create_new_work(settings, self._clock.now())
        self._jobs.save(job)
        try:
            self._launcher.launch(job.id)
        except Exception:
            logger.exception("生成ジョブを起動できませんでした: %s", job.id)
            job.fail(FailureReason(None, LAUNCH_FAILED_MESSAGE, retryable=True), self._clock.now())
            self._jobs.save(job)
            raise
        return JobView.of(job, self._max_revisions)

    def _settings(self, request: NewWorkRequest) -> GenerationSettings:
        errors: list[FieldError] = []
        event = _parse("event", lambda: EventQuery(request.event), errors)
        publisher = _parse(
            "publisher",
            lambda: (
                Publisher.default() if request.publisher is None else Publisher(request.publisher)
            ),
            errors,
        )
        medium = _parse("medium", lambda: _medium(request.medium), errors)
        if errors or event is None or publisher is None or medium is None:
            raise InvalidInputError(errors)
        return GenerationSettings(
            event_query=event,
            medium=medium,
            publisher=publisher,
            additional_instruction=None,
            model_names=self._model_names,
            prompt_versions=self._prompt_versions,
        )


def _medium(value: str | None) -> Medium:
    if value is None:
        return Medium.KAWARABAN
    try:
        return Medium(value)
    except ValueError:
        raise ValueError(INVALID_MEDIUM_MESSAGE) from None


def _parse[T](field: str, build: Callable[[], T], errors: list[FieldError]) -> T | None:
    """値オブジェクトを作る. 失敗したらフィールドのエラーとして集める（入力値は含めない）."""
    try:
        return build()
    except ValueError as error:
        errors.append(FieldError(field, str(error)))
        return None
