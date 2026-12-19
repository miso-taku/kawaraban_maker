"""テスト用のジョブ起動（起動したジョブIDを記録するだけ）."""

from uuid import UUID

from kawaraban_maker.application.ports.job_launcher import JobLauncher


class FakeJobLauncher(JobLauncher):
    def __init__(self, error: Exception | None = None) -> None:
        self.launched: list[UUID] = []
        self._error = error

    def launch(self, job_id: UUID) -> None:
        if self._error is not None:
            raise self._error
        self.launched.append(job_id)
