"""UC-04, UC-05 部分再生成を開始する."""

import logging
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import replace

from kawaraban_maker.application.dto.generation_requests import RegenerationRequest
from kawaraban_maker.application.dto.views import JobView
from kawaraban_maker.application.errors import FieldError, InvalidInputError
from kawaraban_maker.application.ports.clock import Clock
from kawaraban_maker.application.ports.job_launcher import JobLauncher
from kawaraban_maker.application.usecases._find_work import find_work
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobKind
from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from kawaraban_maker.domain.repositories.work_repository import WorkRepository
from kawaraban_maker.domain.services.generation_concurrency_policy import (
    GenerationConcurrencyPolicy,
)

logger = logging.getLogger(__name__)

MAX_INSTRUCTION_LENGTH = 500
LAUNCH_FAILED_MESSAGE = "再生成を開始できませんでした。もう一度お試しください"
INVALID_ELEMENT_MESSAGE = "再生成できるのは表題・見出し・本文・背景・挿絵です"
INSTRUCTION_TOO_LONG_MESSAGE = f"追加指示は{MAX_INSTRUCTION_LENGTH}文字以内で入力してください"

_KINDS = {
    ElementKind.TITLE: JobKind.TEXT_REGENERATION,
    ElementKind.HEADLINE: JobKind.TEXT_REGENERATION,
    ElementKind.BODY: JobKind.TEXT_REGENERATION,
    ElementKind.BACKGROUND: JobKind.IMAGE_REGENERATION,
    ElementKind.ILLUSTRATION: JobKind.IMAGE_REGENERATION,
}


class StartRegeneration:
    """対象の構成要素を追加指示つきで作り直す、受付済みの再生成ジョブを保存して起動する.

    同期メソッドで、await を挟まずに呼ぶことで二重起動を防ぐ（新規生成と同じ）。
    """

    def __init__(
        self,
        jobs: GenerationJobRepository,
        works: WorkRepository,
        launcher: JobLauncher,
        clock: Clock,
        model_names: Mapping[str, str],
        prompt_versions: Mapping[str, str],
        max_revisions: int,
        policy: GenerationConcurrencyPolicy | None = None,
    ) -> None:
        self._jobs = jobs
        self._works = works
        self._launcher = launcher
        self._clock = clock
        self._model_names = dict(model_names)
        self._prompt_versions = dict(prompt_versions)
        self._max_revisions = max_revisions
        self._policy = policy or GenerationConcurrencyPolicy()

    def execute(self, request: RegenerationRequest) -> JobView:
        """ジョブを受け付ける.

        Raises:
            InvalidInputError: 対象の名前・追加指示が不正な場合.
            WorkNotFoundError / VersionNotFoundError: 作品・バージョンがない場合.
            ElementNotInMediumError: 媒体にない構成要素を指定した場合.
            GenerationAlreadyRunningError: 進行中のジョブがある場合.
        """
        element = _element(request)
        work = find_work(self._works, request.work_id)
        base = work.version(request.number)
        settings = replace(
            base.settings.with_instruction(request.instruction),
            model_names=self._model_names,
            prompt_versions=self._prompt_versions,
        )
        job = GenerationJob.create_regeneration(
            _KINDS[element],
            settings,
            work.id,
            base.version_id,
            (element,),
            self._clock.now(),
        )
        self._policy.ensure_can_start(self._jobs.find_active())
        self._jobs.save(job)
        try:
            self._launcher.launch(job.id)
        except Exception:
            logger.exception("再生成ジョブを起動できませんでした: %s", job.id)
            job.fail(FailureReason(None, LAUNCH_FAILED_MESSAGE, retryable=True), self._clock.now())
            self._jobs.save(job)
            raise
        return JobView.of(job, self._max_revisions)


def _element(request: RegenerationRequest) -> ElementKind:
    errors: list[FieldError] = []
    element: ElementKind | None = None
    with suppress(ValueError):
        element = ElementKind(request.element)
    if element not in _KINDS:
        errors.append(FieldError("element", INVALID_ELEMENT_MESSAGE))
    if len((request.instruction or "").strip()) > MAX_INSTRUCTION_LENGTH:
        errors.append(FieldError("instruction", INSTRUCTION_TOO_LONG_MESSAGE))
    if errors or element is None:
        raise InvalidInputError(errors)
    return element
