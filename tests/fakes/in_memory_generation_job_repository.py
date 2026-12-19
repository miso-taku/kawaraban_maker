"""テスト用の生成ジョブリポジトリ（インメモリ）."""

import copy
from uuid import UUID

from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)


class InMemoryGenerationJobRepository(GenerationJobRepository):
    def __init__(self) -> None:
        self._jobs: dict[UUID, GenerationJob] = {}

    def find_by_id(self, job_id: UUID) -> GenerationJob | None:
        job = self._jobs.get(job_id)
        return copy.deepcopy(job) if job is not None else None

    def find_active(self) -> list[GenerationJob]:
        active = [job for job in self._jobs.values() if job.status.is_active]
        return [copy.deepcopy(job) for job in sorted(active, key=lambda job: job.created_at)]

    def save(self, job: GenerationJob) -> None:
        # 呼び出し側が保存後に変更しても、保存し直すまで反映しない
        self._jobs[job.id] = copy.deepcopy(job)
