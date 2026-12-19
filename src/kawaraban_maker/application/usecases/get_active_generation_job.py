"""進行中の生成ジョブを取得する（画面の再読み込み時の復帰用）."""

from kawaraban_maker.application.dto.views import JobView
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)


class GetActiveGenerationJob:
    """進行中のジョブ（最も古いもの）を返す. なければ None."""

    def __init__(self, jobs: GenerationJobRepository, max_revisions: int) -> None:
        self._jobs = jobs
        self._max_revisions = max_revisions

    def execute(self) -> JobView | None:
        active = self._jobs.find_active()
        return JobView.of(active[0], self._max_revisions) if active else None
