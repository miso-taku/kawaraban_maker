"""新規生成の開始（UC-01）のテスト."""

import pytest

from kawaraban_maker.application.dto.generation_requests import NewWorkRequest
from kawaraban_maker.application.errors import FieldError, InvalidInputError
from kawaraban_maker.application.usecases.start_new_work_generation import (
    StartNewWorkGeneration,
)
from kawaraban_maker.domain.exceptions import GenerationAlreadyRunningError
from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStatus
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from tests.fakes.builders import FIXED_NOW, a_new_work_job
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_job_launcher import FakeJobLauncher
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository

MODEL_NAMES = {"reporter": "fake"}
PROMPT_VERSIONS = {"reporter": "fake-v1"}


@pytest.fixture
def jobs() -> InMemoryGenerationJobRepository:
    return InMemoryGenerationJobRepository()


@pytest.fixture
def launcher() -> FakeJobLauncher:
    return FakeJobLauncher()


def _usecase(
    jobs: InMemoryGenerationJobRepository, launcher: FakeJobLauncher
) -> StartNewWorkGeneration:
    return StartNewWorkGeneration(
        jobs, launcher, FakeClock(), MODEL_NAMES, PROMPT_VERSIONS, max_revisions=3
    )


class Test受付:
    def test_受付済みのジョブを保存して起動する(
        self, jobs: InMemoryGenerationJobRepository, launcher: FakeJobLauncher
    ) -> None:
        view = _usecase(jobs, launcher).execute(
            NewWorkRequest("黒船来航", publisher="江戸瓦版屋", medium="tatefuda")
        )

        job = jobs.find_by_id(view.job_id)
        assert job is not None
        assert job.status is JobStatus.QUEUED
        assert job.kind is JobKind.NEW_WORK
        assert job.created_at == FIXED_NOW
        assert job.settings.event_query.text == "黒船来航"
        assert job.settings.publisher == Publisher("江戸瓦版屋")
        assert job.medium is Medium.TATEFUDA
        assert dict(job.settings.model_names) == MODEL_NAMES
        assert dict(job.settings.prompt_versions) == PROMPT_VERSIONS
        assert launcher.launched == [job.id]
        assert view.status == "queued"
        assert view.max_revisions == 3

    def test_発行元と媒体を省略すると初期値を使う(
        self, jobs: InMemoryGenerationJobRepository, launcher: FakeJobLauncher
    ) -> None:
        view = _usecase(jobs, launcher).execute(NewWorkRequest("  黒船来航  "))

        job = jobs.find_by_id(view.job_id)
        assert job is not None
        assert job.settings.publisher == Publisher.default()
        assert job.medium is Medium.KAWARABAN
        assert job.settings.event_query.text == "黒船来航"
        assert job.settings.additional_instruction is None


class Test入力検証:
    def test_不正な項目をまとめて返しジョブを作らない(
        self, jobs: InMemoryGenerationJobRepository, launcher: FakeJobLauncher
    ) -> None:
        request = NewWorkRequest(" ", publisher="版" * 31, medium="newspaper")

        with pytest.raises(InvalidInputError) as caught:
            _usecase(jobs, launcher).execute(request)

        fields = [error.field for error in caught.value.errors]
        assert fields == ["event", "publisher", "medium"]
        assert caught.value.errors[0] == FieldError("event", "出来事を入力してください")
        assert jobs.find_active() == []
        assert launcher.launched == []

    def test_長すぎる出来事は受け付けない(
        self, jobs: InMemoryGenerationJobRepository, launcher: FakeJobLauncher
    ) -> None:
        with pytest.raises(InvalidInputError) as caught:
            _usecase(jobs, launcher).execute(NewWorkRequest("出" * 201))

        assert [error.field for error in caught.value.errors] == ["event"]
        assert "200" in caught.value.errors[0].message

    def test_空白だけの発行元は受け付けない(
        self, jobs: InMemoryGenerationJobRepository, launcher: FakeJobLauncher
    ) -> None:
        with pytest.raises(InvalidInputError) as caught:
            _usecase(jobs, launcher).execute(NewWorkRequest("黒船来航", publisher="  "))

        assert [error.field for error in caught.value.errors] == ["publisher"]

    def test_入力値そのものはエラーに含めない(
        self, jobs: InMemoryGenerationJobRepository, launcher: FakeJobLauncher
    ) -> None:
        with pytest.raises(InvalidInputError) as caught:
            _usecase(jobs, launcher).execute(NewWorkRequest("黒船", medium="<script>"))

        assert all("<script>" not in error.message for error in caught.value.errors)


class Test同時生成:
    def test_進行中のジョブがあれば始めない(
        self, jobs: InMemoryGenerationJobRepository, launcher: FakeJobLauncher
    ) -> None:
        running = a_new_work_job()
        jobs.save(running)

        with pytest.raises(GenerationAlreadyRunningError):
            _usecase(jobs, launcher).execute(NewWorkRequest("黒船来航"))

        assert [job.id for job in jobs.find_active()] == [running.id]
        assert launcher.launched == []


class Test起動の失敗:
    def test_起動できなければジョブを失敗にして送出する(
        self, jobs: InMemoryGenerationJobRepository
    ) -> None:
        launcher = FakeJobLauncher(error=RuntimeError("shutting down"))

        with pytest.raises(RuntimeError):
            _usecase(jobs, launcher).execute(NewWorkRequest("黒船来航"))

        assert jobs.find_active() == []
