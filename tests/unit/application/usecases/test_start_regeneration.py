"""部分再生成の開始（UC-04, UC-05）のテスト."""

from uuid import uuid4

import pytest

from kawaraban_maker.application.dto.generation_requests import RegenerationRequest
from kawaraban_maker.application.errors import InvalidInputError, WorkNotFoundError
from kawaraban_maker.application.usecases.start_regeneration import (
    MAX_INSTRUCTION_LENGTH,
    StartRegeneration,
)
from kawaraban_maker.domain.exceptions import (
    ElementNotInMediumError,
    GenerationAlreadyRunningError,
    VersionNotFoundError,
)
from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStatus
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from tests.fakes.builders import a_new_work_job, a_work
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_job_launcher import FakeJobLauncher
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository

MODEL_NAMES = {"reporter": "gpt-new"}
PROMPT_VERSIONS = {"reporter": "v9"}


class Env:
    def __init__(self, medium: Medium = Medium.KAWARABAN) -> None:
        self.jobs = InMemoryGenerationJobRepository()
        self.works = InMemoryWorkRepository()
        self.launcher = FakeJobLauncher()
        self.work = a_work(medium)
        self.works.save(self.work)
        self.usecase = StartRegeneration(
            self.jobs, self.works, self.launcher, FakeClock(), MODEL_NAMES, PROMPT_VERSIONS, 3
        )

    def request(self, element: str = "headline", instruction: str | None = "驚きを込めて"):  # type: ignore[no-untyped-def]
        return RegenerationRequest(self.work.id, 1, element, instruction)


class Test受付:
    def test_文章の再生成のジョブを保存して起動する(self) -> None:
        env = Env()

        view = env.usecase.execute(env.request("headline"))

        job = env.jobs.find_by_id(view.job_id)
        assert job is not None
        assert job.status is JobStatus.QUEUED
        assert job.kind is JobKind.TEXT_REGENERATION
        assert job.target_elements == {ElementKind.HEADLINE}
        assert job.work_id == env.work.id
        assert job.base_version_id == env.work.version(1).version_id
        assert job.settings.additional_instruction == "驚きを込めて"
        assert env.launcher.launched == [job.id]
        assert view.status == "queued"
        assert view.kind == "text_regeneration"

    @pytest.mark.parametrize("element", ["background", "illustration"])
    def test_画像の再生成の種類になる(self, element: str) -> None:
        env = Env()

        view = env.usecase.execute(env.request(element))

        assert view.kind == "image_regeneration"

    def test_設定は元バージョンを引き継ぎ使用モデルだけ現在のものにする(self) -> None:
        env = Env()

        view = env.usecase.execute(env.request("body"))

        job = env.jobs.find_by_id(view.job_id)
        assert job is not None
        base = env.work.version(1).settings
        assert job.settings.event_query == base.event_query
        assert job.settings.publisher == base.publisher
        assert dict(job.settings.model_names) == MODEL_NAMES
        assert dict(job.settings.prompt_versions) == PROMPT_VERSIONS

    @pytest.mark.parametrize("instruction", [None, "", "  "])
    def test_追加指示は省略できる(self, instruction: str | None) -> None:
        env = Env()

        view = env.usecase.execute(env.request("body", instruction))

        job = env.jobs.find_by_id(view.job_id)
        assert job is not None
        assert job.settings.additional_instruction is None

    def test_追加指示は上限の長さまで受け付ける(self) -> None:
        env = Env()

        env.usecase.execute(env.request("body", "あ" * MAX_INSTRUCTION_LENGTH))


class Test拒否:
    def test_未知の構成要素は入力エラー(self) -> None:
        env = Env()

        with pytest.raises(InvalidInputError) as raised:
            env.usecase.execute(env.request("publisher"))

        assert raised.value.errors[0].field == "element"
        assert env.launcher.launched == []

    def test_長すぎる追加指示は入力エラー(self) -> None:
        env = Env()

        with pytest.raises(InvalidInputError) as raised:
            env.usecase.execute(env.request("body", "あ" * (MAX_INSTRUCTION_LENGTH + 1)))

        assert raised.value.errors[0].field == "instruction"

    @pytest.mark.parametrize("element", ["headline", "illustration"])
    def test_媒体にない構成要素は再生成できない(self, element: str) -> None:
        env = Env(Medium.TATEFUDA)

        with pytest.raises(ElementNotInMediumError):
            env.usecase.execute(env.request(element))

        assert env.launcher.launched == []
        assert env.jobs.find_active() == []

    def test_作品がなければ作品が見つからない(self) -> None:
        env = Env()

        with pytest.raises(WorkNotFoundError):
            env.usecase.execute(RegenerationRequest(uuid4(), 1, "body", None))

    def test_バージョンがなければバージョンが見つからない(self) -> None:
        env = Env()

        with pytest.raises(VersionNotFoundError):
            env.usecase.execute(RegenerationRequest(env.work.id, 9, "body", None))

    def test_別の生成が実行中なら開始できない(self) -> None:
        env = Env()
        env.jobs.save(a_new_work_job())

        with pytest.raises(GenerationAlreadyRunningError):
            env.usecase.execute(env.request("body"))

        assert env.launcher.launched == []

    def test_起動できなければジョブを失敗にして例外を返す(self) -> None:
        env = Env()
        env.launcher = FakeJobLauncher(RuntimeError("closed"))
        env.usecase = StartRegeneration(
            env.jobs, env.works, env.launcher, FakeClock(), MODEL_NAMES, PROMPT_VERSIONS, 3
        )

        with pytest.raises(RuntimeError):
            env.usecase.execute(env.request("body"))

        assert env.jobs.find_active() == []
