"""生成ジョブAPI（functional-design.md 8.2〜8.3節）の統合テスト."""

import asyncio
import threading
import time
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from kawaraban_maker.application.ports.generation_workflow import (
    GenerationFailedError,
    GenerationWorkflow,
)
from kawaraban_maker.application.ports.job_launcher import LauncherClosedError
from kawaraban_maker.application.usecases.get_active_generation_job import (
    GetActiveGenerationJob,
)
from kawaraban_maker.application.usecases.get_generation_job import GetGenerationJob
from kawaraban_maker.application.usecases.run_generation_job import RunGenerationJob
from kawaraban_maker.application.usecases.start_new_work_generation import (
    StartNewWorkGeneration,
)
from kawaraban_maker.application.usecases.start_regeneration import StartRegeneration
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.infrastructure.workflow.job_runner import JobRunner
from kawaraban_maker.presentation.api.app import AppOptions, GenerationServices, create_app
from tests.fakes.builders import a_draft
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_job_launcher import FakeJobLauncher
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository

BASE_URL = "http://127.0.0.1"
JOBS_URL = "/api/generation-jobs"


class GateWorkflow(GenerationWorkflow):
    """gate が開くまで調査の工程で待ち、開いたら下書きを返す（fail なら失敗する）."""

    def __init__(self, jobs: InMemoryGenerationJobRepository) -> None:
        self.gate = threading.Event()
        self.fail = False
        self._jobs = jobs

    async def run(self, job: GenerationJob) -> VersionDraft:
        job.enter_step(JobStep.RESEARCHING)
        self._jobs.save(job)
        while not self.gate.is_set():
            await asyncio.sleep(0.01)
        if self.fail:
            raise GenerationFailedError(
                FailureReason(JobStep.RESEARCHING, "歴史考証の修正が上限に達しました", True)
            )
        return a_draft(job.medium, event_name=job.settings.event_query.text)


class Api:
    def __init__(self, client: TestClient, workflow: GateWorkflow) -> None:
        self.client = client
        self.workflow = workflow

    def post(self, body: dict[str, Any]) -> Any:
        return self.client.post(JOBS_URL, json=body)

    def wait_finished(self, job_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            body: dict[str, Any] = self.client.get(f"{JOBS_URL}/{job_id}").json()
            if body["status"] in ("succeeded", "failed"):
                return body
            time.sleep(0.02)
        raise AssertionError("ジョブが終わりません")


@pytest.fixture
def api() -> Iterator[Api]:
    jobs = InMemoryGenerationJobRepository()
    works = InMemoryWorkRepository()
    clock = FakeClock()
    workflow = GateWorkflow(jobs)
    runner = JobRunner(RunGenerationJob(jobs, works, workflow, clock).execute)
    services = GenerationServices(
        start_new_work=StartNewWorkGeneration(
            jobs, runner, clock, {"reporter": "fake"}, {"reporter": "fake-v1"}, max_revisions=3
        ),
        start_regeneration=StartRegeneration(jobs, works, runner, clock, {}, {}, 3),
        get_job=GetGenerationJob(jobs, works, max_revisions=3),
        get_active_job=GetActiveGenerationJob(jobs, max_revisions=3),
    )
    with TestClient(create_app(AppOptions(), services), base_url=BASE_URL) as client:
        yield Api(client, workflow)
        workflow.gate.set()


class Test新規生成の開始:
    def test_受け付けて202とジョブIDを返す(self, api: Api) -> None:
        response = api.post({"event": "黒船来航", "publisher": "江戸瓦版屋", "medium": "tatefuda"})

        assert response.status_code == 202
        body = response.json()
        assert body["status"] == "queued"
        assert api.client.get(f"{JOBS_URL}/{body['job_id']}").status_code == 200

    def test_不正な入力はフィールドごとに400で返す(self, api: Api) -> None:
        response = api.post({"event": " ", "medium": "newspaper"})

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert [e["field"] for e in error["details"]["errors"]] == ["event", "medium"]
        assert api.client.get(f"{JOBS_URL}/active").json() == {"job": None}

    def test_出来事がなければ400(self, api: Api) -> None:
        response = api.post({"medium": "kawaraban"})

        assert response.status_code == 400
        assert response.json()["error"]["code"] == "INVALID_INPUT"

    def test_生成中に続けて開始すると409(self, api: Api) -> None:
        assert api.post({"event": "黒船来航"}).status_code == 202

        response = api.post({"event": "桜田門外の変"})

        assert response.status_code == 409
        error = response.json()["error"]
        assert error["code"] == "GENERATION_ALREADY_RUNNING"
        assert error["message"] == "別の生成が実行中です。完了してから再度お試しください。"


class Testジョブ状態:
    def test_完了までポーリングすると結果の作品とバージョン番号が入る(self, api: Api) -> None:
        job_id = api.post({"event": "黒船来航"}).json()["job_id"]
        api.workflow.gate.set()

        body = api.wait_finished(job_id)

        assert body["status"] == "succeeded"
        assert body["kind"] == "new_work"
        assert body["completed_steps"] == ["researching", "saving"]
        assert body["max_revisions"] == 3
        assert body["failure"] is None
        assert body["result"]["version_number"] == 1
        assert body["started_at"] is not None
        assert body["finished_at"] is not None

    def test_失敗理由を返す(self, api: Api) -> None:
        api.workflow.fail = True
        job_id = api.post({"event": "黒船来航"}).json()["job_id"]
        api.workflow.gate.set()

        body = api.wait_finished(job_id)

        assert body["status"] == "failed"
        assert body["failure"] == {
            "step": "researching",
            "message": "歴史考証の修正が上限に達しました",
            "retryable": True,
        }
        assert body["result"] is None

    def test_存在しないジョブは404(self, api: Api) -> None:
        response = api.client.get(f"{JOBS_URL}/{uuid4()}")

        assert response.status_code == 404
        assert response.json()["error"] == {
            "code": "NOT_FOUND",
            "message": "ジョブが見つかりません",
            "details": {},
        }

    def test_ジョブIDの形式が不正なら400(self, api: Api) -> None:
        assert api.client.get(f"{JOBS_URL}/not-a-uuid").status_code == 400


class Test進行中のジョブ:
    def test_進行中のジョブを返す(self, api: Api) -> None:
        job_id = api.post({"event": "黒船来航"}).json()["job_id"]

        body = api.client.get(f"{JOBS_URL}/active").json()

        assert body["job"]["job_id"] == job_id
        assert body["job"]["status"] in ("queued", "running")

    def test_進行中のジョブがなければnull(self, api: Api) -> None:
        assert api.client.get(f"{JOBS_URL}/active").json() == {"job": None}


def test_生成のサービスがなければ生成APIはない() -> None:
    client = TestClient(create_app(AppOptions()), base_url=BASE_URL)

    assert client.post(JOBS_URL, json={"event": "黒船来航"}).status_code == 404


def test_終了処理中に開始すると503() -> None:
    jobs = InMemoryGenerationJobRepository()
    works = InMemoryWorkRepository()
    launcher = FakeJobLauncher(error=LauncherClosedError("終了処理中"))
    services = GenerationServices(
        start_new_work=StartNewWorkGeneration(jobs, launcher, FakeClock(), {}, {}, max_revisions=3),
        start_regeneration=StartRegeneration(jobs, works, launcher, FakeClock(), {}, {}, 3),
        get_job=GetGenerationJob(jobs, works, max_revisions=3),
        get_active_job=GetActiveGenerationJob(jobs, max_revisions=3),
    )
    client = TestClient(create_app(AppOptions(), services), base_url=BASE_URL)

    response = client.post(JOBS_URL, json={"event": "黒船来航"})

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert jobs.find_active() == []
