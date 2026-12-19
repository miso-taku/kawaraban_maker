"""テスト用の生成ワークフロー（決まった下書きを返す、または例外を送出する）."""

from collections.abc import Sequence

from kawaraban_maker.application.ports.generation_workflow import GenerationWorkflow
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from tests.fakes.builders import a_draft


class FakeWorkflow(GenerationWorkflow):
    """指定した工程を順に進めて保存し、下書きを返す（error があれば最後の工程で送出する）."""

    def __init__(
        self,
        jobs: GenerationJobRepository,
        draft: VersionDraft | None = None,
        error: BaseException | None = None,
        steps: Sequence[JobStep] = (JobStep.RESEARCHING, JobStep.TYPESETTING),
    ) -> None:
        self._jobs = jobs
        self._draft = draft
        self._error = error
        self._steps = tuple(steps)
        self.runs = 0

    async def run(self, job: GenerationJob) -> VersionDraft:
        self.runs += 1
        for step in self._steps:
            job.enter_step(step)
            self._jobs.save(job)
        if self._error is not None:
            raise self._error
        return self._draft or a_draft(job.medium, event_name=job.settings.event_query.text)
