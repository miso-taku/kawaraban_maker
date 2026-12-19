"""手動編集API（functional-design.md 8.7節）の統合テスト."""

from dataclasses import dataclass
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from kawaraban_maker.application.usecases.edit_version_manually import EditVersionManually
from kawaraban_maker.application.usecases.get_work import GetWork
from kawaraban_maker.application.usecases.get_work_version import GetWorkVersion
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.presentation.api.app import AppOptions, create_app
from kawaraban_maker.presentation.api.services import WorkServices
from tests.fakes.builders import a_new_work_job, a_work
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_typesetter import FakeTypesetter
from tests.fakes.in_memory_asset_store import InMemoryAssetStore
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository

BASE_URL = "http://127.0.0.1"


@dataclass
class Env:
    client: TestClient
    works: InMemoryWorkRepository
    jobs: InMemoryGenerationJobRepository
    typesetter: FakeTypesetter

    def add_work(self, medium: Medium = Medium.KAWARABAN) -> Work:
        work = a_work(medium)
        self.works.save(work)
        return work

    def post(self, work: Work, body: dict[str, str], number: int = 1):  # type: ignore[no-untyped-def]
        return self.client.post(f"/api/works/{work.id}/versions/{number}/edits", json=body)


def _env(overflows: list[frozenset[ElementKind]] | None = None) -> Env:
    works = InMemoryWorkRepository()
    jobs = InMemoryGenerationJobRepository()
    typesetter = FakeTypesetter(overflows=overflows or [])
    edit = EditVersionManually(works, jobs, InMemoryAssetStore(), typesetter, FakeClock())
    services = WorkServices(
        list_works=None,  # type: ignore[arg-type]
        get_work=GetWork(works),
        get_version=GetWorkVersion(works),
        get_commentary=None,  # type: ignore[arg-type]
        download_image=None,  # type: ignore[arg-type]
        get_asset=None,  # type: ignore[arg-type]
        edit_version=edit,
    )
    client = TestClient(create_app(AppOptions(), work_services=services), base_url=BASE_URL)
    return Env(client, works, jobs, typesetter)


@pytest.fixture
def env() -> Env:
    return _env()


class Test成功:
    def test_201で新しいバージョンの内容を返す(self, env: Env) -> None:
        work = env.add_work()

        response = env.post(work, {"headline": "浦賀沖に黒船来たる", "publisher": "浦賀報知社"})

        assert response.status_code == 201
        body = response.json()
        assert body["number"] == 2
        assert body["parent_number"] == 1
        assert body["article"]["headline"] == "浦賀沖に黒船来たる"
        assert body["publisher"] == "浦賀報知社"
        assert body["origin"]["kind"] == "manual_edit"
        assert sorted(body["origin"]["changed_elements"]) == ["headline", "publisher"]
        assert [v["number"] for v in body["versions"]] == [1, 2]
        assert body["review_performed"] is False

    def test_元のバージョンは閲覧できる(self, env: Env) -> None:
        work = env.add_work()
        env.post(work, {"title": "黒船来たる"})

        first = env.client.get(f"/api/works/{work.id}/versions/1").json()

        assert first["article"]["title"] == work.version(1).article.title


class Test拒否:
    def test_空の入力は項目ごとに400(self, env: Env) -> None:
        response = env.post(env.add_work(), {"title": " ", "publisher": ""})

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert [e["field"] for e in error["details"]["errors"]] == ["title", "publisher"]

    def test_変更項目がなければ400(self, env: Env) -> None:
        response = env.post(env.add_work(), {})

        assert response.status_code == 400
        assert response.json()["error"]["details"]["errors"][0]["field"] == "changes"

    def test_立て札の見出しは400(self, env: Env) -> None:
        response = env.post(env.add_work(Medium.TATEFUDA), {"headline": "見出し"})

        assert response.status_code == 400
        assert response.json()["error"]["code"] == "INVALID_INPUT"

    def test_作品がなければ404(self, env: Env) -> None:
        response = env.client.post(f"/api/works/{uuid4()}/versions/1/edits", json={"title": "題"})

        assert response.status_code == 404

    def test_バージョンがなければ404(self, env: Env) -> None:
        assert env.post(env.add_work(), {"title": "題"}, number=9).status_code == 404

    def test_別の生成が実行中なら409(self, env: Env) -> None:
        work = env.add_work()
        env.jobs.save(a_new_work_job())

        response = env.post(work, {"title": "題"})

        assert response.status_code == 409
        assert response.json()["error"]["code"] == "GENERATION_ALREADY_RUNNING"

    def test_組版で収まらなければ422で対象の要素を返し保存しない(self) -> None:
        env = _env([frozenset({ElementKind.BODY})])
        work = env.add_work()

        response = env.post(work, {"body": "長い本文。" * 100})

        assert response.status_code == 422
        error = response.json()["error"]
        assert error["code"] == "LAYOUT_OVERFLOW"
        assert error["details"]["elements"] == ["body"]
        saved = env.works.find_by_id(work.id)
        assert saved is not None
        assert len(saved.versions) == 1
