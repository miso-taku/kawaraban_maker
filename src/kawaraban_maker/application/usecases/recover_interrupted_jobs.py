"""UC-15 起動時に中断されたジョブを整理する."""

import logging

from kawaraban_maker.application.ports.clock import Clock
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)

logger = logging.getLogger(__name__)

INTERRUPTED_MESSAGE = "アプリが停止したため中断されました"


class RecoverInterruptedJobs:
    """前回の終了時に進行中だったジョブを、再試行できる失敗にする."""

    def __init__(self, jobs: GenerationJobRepository, clock: Clock) -> None:
        self._jobs = jobs
        self._clock = clock

    def execute(self) -> int:
        """整理したジョブの件数を返す."""
        interrupted = self._jobs.find_active()
        for job in interrupted:
            job.fail(FailureReason(job.current_step, INTERRUPTED_MESSAGE, True), self._clock.now())
            self._jobs.save(job)
        if interrupted:
            logger.warning("中断されたジョブを %d 件、失敗にしました", len(interrupted))
        return len(interrupted)
