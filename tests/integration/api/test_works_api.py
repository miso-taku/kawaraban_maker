"""作品閲覧API（functional-design.md 8.4〜8.5節）の統合テスト."""

from dataclasses import dataclass, replace
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from kawaraban_maker.application.ports.work_query_service import WorkSummary
from kawaraban_maker.application.usecases.download_finished_image import DownloadFinishedImage
from kawaraban_maker.application.usecases.get_asset import GetAsset
from kawaraban_maker.application.usecases.get_historical_commentary import (
    GetHistoricalCommentary,
)
from kawaraban_maker.application.usecases.get_work import GetWork
from kawaraban_maker.application.usecases.get_work_version import GetWorkVersion
from kawaraban_maker.application.usecases.list_works import ListWorks
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.presentation.api.app import AppOptions, create_app
from kawaraban_maker.presentation.api.services import WorkServices
from tests.fakes.builders import FIXED_NOW, a_work
from tests.fakes.images import a_png
from tests.fakes.in_memory_asset_store import InMemoryAssetStore
from tests.fakes.in_memory_work_query_service import InMemoryWorkQueryService
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository

BASE_URL = "http://127.0.0.1"


@dataclass
class Env:
    client: TestClient
    works: InMemoryWorkRepository
    assets: InMemoryAssetStore
    summaries: list[WorkSummary]

    def add_work(self, medium: Medium = Medium.KAWARABAN, minutes: int = 0) -> Work:
        """完成画像・サムネイルを保存した作品を登録する."""
        base = a_work(medium)
        version = base.version(1)
        composite = self.assets.put(a_png(), AssetKind.COMPOSITE, AssetOrigin.RENDERED)
        thumbnail = self.assets.put(a_png(4, 6), AssetKind.THUMBNAIL, AssetOrigin.RENDERED)
        draft = replace(
            version.draft, assets=replace(version.assets, composite=composite, thumbnail=thumbnail)
        )
        work = Work.reconstruct(
            base.id,
            base.event_query,
            base.medium,
            FIXED_NOW + timedelta(minutes=minutes),
            [replace(version, draft=draft)],
        )
        self.works.save(work)
        self.summaries.append(
            WorkSummary(
                work_id=work.id,
                event_query=work.event_query.text,
                official_name="黒船来航",
                medium=medium,
                issue_date_text="嘉永六年六月三日",
                latest_version_number=1,
                thumbnail_asset_id=thumbnail.asset_id,
                created_at=work.created_at,
            )
        )
        return work


@pytest.fixture
def env() -> Env:
    works = InMemoryWorkRepository()
    assets = InMemoryAssetStore()
    summaries: list[WorkSummary] = []
    services = WorkServices(
        list_works=ListWorks(InMemoryWorkQueryService(summaries)),
        get_work=GetWork(works),
        get_version=GetWorkVersion(works),
        get_commentary=GetHistoricalCommentary(works),
        download_image=DownloadFinishedImage(works, assets),
        get_asset=GetAsset(assets),
    )
    client = TestClient(create_app(AppOptions(), work_services=services), base_url=BASE_URL)
    return Env(client, works, assets, summaries)


class Test作品一覧:
    def test_新しい順にサムネイルのURL付きで返す(self, env: Env) -> None:
        old = env.add_work(minutes=0)
        new = env.add_work(Medium.TATEFUDA, minutes=5)

        body = env.client.get("/api/works").json()

        assert [item["work_id"] for item in body["items"]] == [str(new.id), str(old.id)]
        first = body["items"][0]
        assert first["event_query"] == "黒船来航"
        assert first["official_name"] == "黒船来航"
        assert first["medium"] == "tatefuda"
        assert first["issue_date_text"] == "嘉永六年六月三日"
        assert first["latest_version_number"] == 1
        thumbnail = env.client.get(first["thumbnail_url"])
        assert thumbnail.status_code == 200
        assert thumbnail.headers["content-type"] == "image/png"

    def test_作品がなければ空の一覧(self, env: Env) -> None:
        assert env.client.get("/api/works").json() == {"items": []}

    def test_limitとoffsetで区切る(self, env: Env) -> None:
        for minutes in range(3):
            env.add_work(minutes=minutes)

        body = env.client.get("/api/works", params={"limit": 1, "offset": 1}).json()

        assert len(body["items"]) == 1

    @pytest.mark.parametrize(
        "params", [{"limit": 0}, {"limit": 201}, {"offset": -1}, {"limit": "abc"}]
    )
    def test_範囲外の指定は400(self, env: Env, params: dict[str, str | int]) -> None:
        response = env.client.get("/api/works", params=params)

        assert response.status_code == 400
        assert response.json()["error"]["code"] == "INVALID_INPUT"


class Test作品:
    def test_作品とバージョン一覧を返す(self, env: Env) -> None:
        work = env.add_work()

        body = env.client.get(f"/api/works/{work.id}").json()

        assert body["work_id"] == str(work.id)
        assert body["event_query"] == "黒船来航"
        assert body["medium"] == "kawaraban"
        assert body["versions"] == [
            {
                "number": 1,
                "parent_number": None,
                "origin_kind": "initial",
                "saved_at": body["versions"][0]["saved_at"],
            }
        ]

    def test_存在しない作品は404(self, env: Env) -> None:
        response = env.client.get(f"/api/works/{uuid4()}")

        assert response.status_code == 404
        assert response.json()["error"] == {
            "code": "NOT_FOUND",
            "message": "作品が見つかりません",
            "details": {},
        }

    def test_作品IDの形式が不正なら400(self, env: Env) -> None:
        assert env.client.get("/api/works/not-a-uuid").status_code == 400


class Testバージョン:
    def test_瓦版のバージョンの内容と画像のURLを返す(self, env: Env) -> None:
        work = env.add_work()

        body = env.client.get(f"/api/works/{work.id}/versions/1").json()

        assert body["work_id"] == str(work.id)
        assert body["number"] == 1
        assert body["parent_number"] is None
        assert body["medium"] == "kawaraban"
        assert body["origin"]["kind"] == "initial"
        assert body["origin"]["instruction"] is None
        assert body["article"]["title"] == "黒船来航"
        assert body["article"]["headline"] == "浦賀沖に異国船"
        assert body["issue_date"] == {"display_text": "嘉永六年六月三日", "precision": "day"}
        assert body["review_performed"] is True
        assert [v["number"] for v in body["versions"]] == [1]
        images = body["images"]
        assert images["finished_url"] == f"/api/works/{work.id}/versions/1/image.png"
        for key in ("thumbnail_url", "background_url", "illustration_url"):
            assert images[key].startswith("/api/assets/")

    def test_立て札は挿絵のURLがない(self, env: Env) -> None:
        work = env.add_work(Medium.TATEFUDA)

        body = env.client.get(f"/api/works/{work.id}/versions/1").json()

        assert body["article"]["headline"] is None
        assert body["images"]["illustration_url"] is None

    def test_存在しないバージョンは404(self, env: Env) -> None:
        work = env.add_work()

        for number in (0, 2):
            response = env.client.get(f"/api/works/{work.id}/versions/{number}")
            assert response.status_code == 404
            assert response.json()["error"]["message"] == "バージョンが見つかりません"

    def test_存在しない作品のバージョンは404(self, env: Env) -> None:
        response = env.client.get(f"/api/works/{uuid4()}/versions/1")

        assert response.status_code == 404
        assert response.json()["error"]["message"] == "作品が見つかりません"

    def test_バージョン番号が整数でなければ400(self, env: Env) -> None:
        work = env.add_work()

        assert env.client.get(f"/api/works/{work.id}/versions/latest").status_code == 400


class Test歴史解説:
    def test_調査結果と免責を返す(self, env: Env) -> None:
        work = env.add_work()
        research = work.version(1).research

        body = env.client.get(f"/api/works/{work.id}/versions/1/commentary").json()

        assert body["official_name"] == research.official_name
        assert body["reporting_point"]["date_text"] == "1853年7月8日"
        assert {c["kind"] for c in body["claims"]} == {"fact", "fiction"}
        fact = next(c for c in body["claims"] if c["kind"] == "fact")
        assert fact["sources"] == [str(research.sources[0].source_id)]
        assert body["sources"][0]["excerpt"] == research.sources[0].excerpt
        assert body["review"]["performed"] is True
        assert body["review"]["mandatory_passed"]["QA-11"] is True
        assert body["later_developments"] == []
        assert body["disclaimer"] == (
            "この作品は史実に基づいてAIが創作したものです。実在の史料ではありません。"
        )

    def test_存在しないバージョンは404(self, env: Env) -> None:
        work = env.add_work()

        response = env.client.get(f"/api/works/{work.id}/versions/3/commentary")

        assert response.status_code == 404


class Test完成画像:
    def test_PNGを返す(self, env: Env) -> None:
        work = env.add_work()

        response = env.client.get(f"/api/works/{work.id}/versions/1/image.png")

        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert response.headers["cache-control"] == "private, max-age=31536000, immutable"
        assert response.content == a_png()

    def test_存在しない作品は404(self, env: Env) -> None:
        assert env.client.get(f"/api/works/{uuid4()}/versions/1/image.png").status_code == 404

    def test_画像が保存されていなければ404(self, env: Env) -> None:
        work = a_work()
        env.works.save(work)

        response = env.client.get(f"/api/works/{work.id}/versions/1/image.png")

        assert response.status_code == 404
        assert response.json()["error"]["message"] == "画像が見つかりません"


class Test画像素材:
    def test_素材を返す(self, env: Env) -> None:
        asset = env.assets.put(a_png(), AssetKind.BACKGROUND, AssetOrigin.AI_GENERATED)

        response = env.client.get(f"/api/assets/{asset.asset_id}")

        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert response.headers["cache-control"] == "private, max-age=31536000, immutable"
        assert response.content == a_png()

    def test_存在しない素材は404(self, env: Env) -> None:
        assert env.client.get(f"/api/assets/{uuid4()}").status_code == 404

    def test_素材IDの形式が不正なら400(self, env: Env) -> None:
        assert env.client.get("/api/assets/..%2F..%2Fsecret").status_code in (400, 404)
        assert env.client.get("/api/assets/not-a-uuid").status_code == 400


def test_閲覧のサービスがなければ閲覧APIはない() -> None:
    client = TestClient(create_app(AppOptions()), base_url=BASE_URL)

    assert client.get("/api/works").status_code == 404
    assert client.get(f"/api/assets/{uuid4()}").status_code == 404
