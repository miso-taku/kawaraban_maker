"""部分再生成API（functional-design.md 8.6節）の統合テスト."""

import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from kawaraban_maker.application.usecases.get_active_generation_job import GetActiveGenerationJob
from kawaraban_maker.application.usecases.get_generation_job import GetGenerationJob
from kawaraban_maker.application.usecases.run_generation_job import RunGenerationJob
from kawaraban_maker.application.usecases.start_new_work_generation import StartNewWorkGeneration
from kawaraban_maker.application.usecases.start_regeneration import StartRegeneration
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.domain.models.work.version_draft import ElementChanges
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.domain.services.version_draft_factory import VersionDraftFactory
from kawaraban_maker.infrastructure.workflow.job_runner import JobRunner
from kawaraban_maker.presentation.api.app import AppOptions, GenerationServices, create_app
from kawaraban_maker.presentation.api.services import WorkServices
from tests.fakes.builders import a_new_work_job, a_work, an_asset
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_workflow import FakeWorkflow
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository

BASE_URL = "http://127.0.0.1"
NEW_BODY = "嘉永六年六月、浦賀沖に異国の大船が並び、人々は驚き騒いだ。" * 6


@dataclass
class Api:
    client: TestClient
    jobs: InMemoryGenerationJobRepository
    works: InMemoryWorkRepository

    def add_work(self, medium: Medium = Medium.KAWARABAN) -> Work:
        work = a_work(medium)
        self.works.save(work)
        return work

    def url(self, work: Work, number: int = 1) -> str:
        return f"/api/works/{work.id}/versions/{number}/regenerations"

    def wait_finished(self, job_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            body: dict[str, Any] = self.client.get(f"/api/generation-jobs/{job_id}").json()
            if body["status"] in ("succeeded", "failed"):
                return body
            time.sleep(0.02)
        raise AssertionError("ジョブが終わりません")


@pytest.fixture
def api() -> Iterator[Api]:
    jobs = InMemoryGenerationJobRepository()
    works = InMemoryWorkRepository()
    clock = FakeClock()
    base = a_work()
    draft = (
        VersionDraftFactory()
        .derive(base.version(1), ElementChanges(body=NEW_BODY), VersionOriginKind.REGENERATION)
        .with_rendered(an_asset(AssetKind.COMPOSITE), an_asset(AssetKind.THUMBNAIL))
    )
    workflow = FakeWorkflow(jobs, draft=draft, steps=(JobStep.WRITING, JobStep.TYPESETTING))
    runner = JobRunner(RunGenerationJob(jobs, works, workflow, clock).execute)
    services = GenerationServices(
        start_new_work=StartNewWorkGeneration(jobs, runner, clock, {}, {}, max_revisions=3),
        start_regeneration=StartRegeneration(jobs, works, runner, clock, {}, {}, 3),
        get_job=GetGenerationJob(jobs, works, max_revisions=3),
        get_active_job=GetActiveGenerationJob(jobs, max_revisions=3),
    )
    work_services = WorkServices(None, None, None, None, None, None)  # type: ignore[arg-type]
    app = create_app(AppOptions(), services, None, work_services)
    with TestClient(app, base_url=BASE_URL) as client:
        found = Api(client, jobs, works)
        found.works.save(base)
        yield found


class Test受付:
    def test_202とジョブIDを返し完了すると新しいバージョンができる(self, api: Api) -> None:
        work = api.works.find_by_id(next(iter(api.works._works)))  # type: ignore[attr-defined]
        assert work is not None

        response = api.client.post(api.url(work), json={"element": "body", "instruction": "驚きを"})

        assert response.status_code == 202
        body = response.json()
        assert body["status"] == "queued"
        done = api.wait_finished(body["job_id"])
        assert done["status"] == "succeeded"
        assert done["kind"] == "text_regeneration"
        assert done["result"] == {"work_id": str(work.id), "version_number": 2}

    def test_追加指示は省略できる(self, api: Api) -> None:
        work = api.works.find_by_id(next(iter(api.works._works)))  # type: ignore[attr-defined]
        assert work is not None

        response = api.client.post(api.url(work), json={"element": "background"})

        assert response.status_code == 202


class Test拒否:
    def _work(self, api: Api) -> Work:
        work = api.works.find_by_id(next(iter(api.works._works)))  # type: ignore[attr-defined]
        assert work is not None
        return work

    def test_未知の構成要素は400(self, api: Api) -> None:
        response = api.client.post(api.url(self._work(api)), json={"element": "publisher"})

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["details"]["errors"][0]["field"] == "element"

    def test_構成要素がなければ400(self, api: Api) -> None:
        response = api.client.post(api.url(self._work(api)), json={})

        assert response.status_code == 400
        assert response.json()["error"]["code"] == "INVALID_INPUT"

    def test_長すぎる追加指示は400(self, api: Api) -> None:
        response = api.client.post(
            api.url(self._work(api)), json={"element": "body", "instruction": "あ" * 501}
        )

        assert response.status_code == 400
        assert response.json()["error"]["details"]["errors"][0]["field"] == "instruction"

    def test_媒体にない構成要素は400(self, api: Api) -> None:
        tatefuda = api.add_work(Medium.TATEFUDA)

        response = api.client.post(api.url(tatefuda), json={"element": "headline"})

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["details"]["errors"][0]["field"] == "element"

    def test_作品がなければ404(self, api: Api) -> None:
        response = api.client.post(
            f"/api/works/{uuid4()}/versions/1/regenerations", json={"element": "body"}
        )

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"

    def test_バージョンがなければ404(self, api: Api) -> None:
        response = api.client.post(api.url(self._work(api), 9), json={"element": "body"})

        assert response.status_code == 404

    def test_別の生成が実行中なら409(self, api: Api) -> None:
        api.jobs.save(a_new_work_job())

        response = api.client.post(api.url(self._work(api)), json={"element": "body"})

        assert response.status_code == 409
        assert response.json()["error"]["code"] == "GENERATION_ALREADY_RUNNING"
