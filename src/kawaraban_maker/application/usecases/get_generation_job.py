"""UC-03 生成ジョブの状態を取得する."""

from uuid import UUID

from kawaraban_maker.application.dto.views import JobView
from kawaraban_maker.application.errors import JobNotFoundError
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from kawaraban_maker.domain.repositories.work_repository import WorkRepository


class GetGenerationJob:
    """ジョブの状態を返す. 完了したジョブは結果のバージョン番号を作品から求める."""

    def __init__(
        self, jobs: GenerationJobRepository, works: WorkRepository, max_revisions: int
    ) -> None:
        self._jobs = jobs
        self._works = works
        self._max_revisions = max_revisions

    def execute(self, job_id: UUID) -> JobView:
        """Raises: JobNotFoundError: ジョブがない場合."""
        job = self._jobs.find_by_id(job_id)
        if job is None:
            raise JobNotFoundError("ジョブが見つかりません")
        return JobView.of(job, self._max_revisions, self._version_number(job))

    def _version_number(self, job: GenerationJob) -> int | None:
        if job.work_id is None or job.result_version_id is None:
            return None
        work = self._works.find_by_id(job.work_id)
        if work is None:  # 作品が削除された
            return None
        return next(
            (v.number for v in work.versions if v.version_id == job.result_version_id), None
        )
