"""作品の閲覧（UC-07〜UC-10）のユースケースのテスト."""

from dataclasses import replace
from datetime import timedelta
from uuid import UUID, uuid4

import pytest

from kawaraban_maker.application.errors import WorkNotFoundError
from kawaraban_maker.application.ports.work_query_service import WorkSummary
from kawaraban_maker.application.usecases.download_finished_image import DownloadFinishedImage
from kawaraban_maker.application.usecases.get_asset import GetAsset
from kawaraban_maker.application.usecases.get_historical_commentary import (
    GetHistoricalCommentary,
)
from kawaraban_maker.application.usecases.get_work import GetWork
from kawaraban_maker.application.usecases.get_work_version import GetWorkVersion
from kawaraban_maker.application.usecases.list_works import ListWorks
from kawaraban_maker.domain.exceptions import AssetNotFoundError, VersionNotFoundError
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.models.work.work import Work
from tests.fakes.builders import FIXED_NOW, a_work
from tests.fakes.images import a_png
from tests.fakes.in_memory_asset_store import InMemoryAssetStore
from tests.fakes.in_memory_work_query_service import InMemoryWorkQueryService
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository


def _summary(minutes: int) -> WorkSummary:
    return WorkSummary(
        work_id=uuid4(),
        event_query="黒船来航",
        official_name="黒船来航",
        medium=Medium.KAWARABAN,
        issue_date_text="嘉永六年六月三日",
        latest_version_number=1,
        thumbnail_asset_id=uuid4(),
        created_at=FIXED_NOW + timedelta(minutes=minutes),
    )


@pytest.fixture
def works() -> InMemoryWorkRepository:
    return InMemoryWorkRepository()


@pytest.fixture
def assets() -> InMemoryAssetStore:
    return InMemoryAssetStore()


@pytest.fixture
def saved_work(works: InMemoryWorkRepository) -> Work:
    work = a_work()
    works.save(work)
    return work


class TestListWorks:
    def test_新しい順に返す(self) -> None:
        old, new = _summary(0), _summary(10)

        view = ListWorks(InMemoryWorkQueryService([old, new])).execute(limit=50, offset=0)

        assert [s.work_id for s in view.items] == [new.work_id, old.work_id]

    def test_作品がなければ空で返す(self) -> None:
        assert ListWorks(InMemoryWorkQueryService()).execute(limit=50, offset=0).items == ()

    def test_件数と読み飛ばしで区切る(self) -> None:
        summaries = [_summary(m) for m in range(5)]
        newest_first = [s.work_id for s in reversed(summaries)]

        view = ListWorks(InMemoryWorkQueryService(summaries)).execute(limit=2, offset=1)

        assert [s.work_id for s in view.items] == newest_first[1:3]

    @pytest.mark.parametrize(("limit", "offset"), [(0, 0), (1, -1)])
    def test_範囲外の指定はValueError(self, limit: int, offset: int) -> None:
        with pytest.raises(ValueError, match="limit"):
            ListWorks(InMemoryWorkQueryService()).execute(limit=limit, offset=offset)


class TestGetWork:
    def test_作品とバージョン一覧を返す(
        self, works: InMemoryWorkRepository, saved_work: Work
    ) -> None:
        view = GetWork(works).execute(saved_work.id)

        assert view.work_id == saved_work.id
        assert [v.number for v in view.versions] == [1]

    def test_作品がなければWorkNotFoundError(self, works: InMemoryWorkRepository) -> None:
        with pytest.raises(WorkNotFoundError):
            GetWork(works).execute(uuid4())


class TestGetWorkVersion:
    def test_指定したバージョンの内容を返す(
        self, works: InMemoryWorkRepository, saved_work: Work
    ) -> None:
        view = GetWorkVersion(works).execute(saved_work.id, 1)

        assert view.work_id == saved_work.id
        assert view.number == 1

    def test_作品がなければWorkNotFoundError(self, works: InMemoryWorkRepository) -> None:
        with pytest.raises(WorkNotFoundError):
            GetWorkVersion(works).execute(uuid4(), 1)

    @pytest.mark.parametrize("number", [0, -1, 2])
    def test_バージョンがなければVersionNotFoundError(
        self, works: InMemoryWorkRepository, saved_work: Work, number: int
    ) -> None:
        with pytest.raises(VersionNotFoundError):
            GetWorkVersion(works).execute(saved_work.id, number)


class TestGetHistoricalCommentary:
    def test_バージョンの歴史解説を返す(
        self, works: InMemoryWorkRepository, saved_work: Work
    ) -> None:
        view = GetHistoricalCommentary(works).execute(saved_work.id, 1)

        assert view.official_name == saved_work.version(1).research.official_name

    def test_作品がなければWorkNotFoundError(self, works: InMemoryWorkRepository) -> None:
        with pytest.raises(WorkNotFoundError):
            GetHistoricalCommentary(works).execute(uuid4(), 1)

    def test_バージョンがなければVersionNotFoundError(
        self, works: InMemoryWorkRepository, saved_work: Work
    ) -> None:
        with pytest.raises(VersionNotFoundError):
            GetHistoricalCommentary(works).execute(saved_work.id, 9)


def _work_with_composite(
    works: InMemoryWorkRepository, assets: InMemoryAssetStore, png: bytes
) -> Work:
    base = a_work()
    stored = assets.put(png, AssetKind.COMPOSITE, AssetOrigin.RENDERED)
    version = base.version(1)
    draft = replace(version.draft, assets=replace(version.assets, composite=stored))
    work = Work.reconstruct(
        base.id,
        base.event_query,
        base.medium,
        base.created_at,
        [replace(version, draft=draft)],
    )
    works.save(work)
    return work


class TestDownloadFinishedImage:
    def test_完成画像のバイト列を返す(
        self, works: InMemoryWorkRepository, assets: InMemoryAssetStore
    ) -> None:
        png = a_png()
        work = _work_with_composite(works, assets, png)

        assert DownloadFinishedImage(works, assets).execute(work.id, 1) == png

    def test_作品がなければWorkNotFoundError(
        self, works: InMemoryWorkRepository, assets: InMemoryAssetStore
    ) -> None:
        with pytest.raises(WorkNotFoundError):
            DownloadFinishedImage(works, assets).execute(uuid4(), 1)

    def test_バージョンがなければVersionNotFoundError(
        self, works: InMemoryWorkRepository, assets: InMemoryAssetStore, saved_work: Work
    ) -> None:
        with pytest.raises(VersionNotFoundError):
            DownloadFinishedImage(works, assets).execute(saved_work.id, 2)

    def test_画像が保存されていなければAssetNotFoundError(
        self, works: InMemoryWorkRepository, assets: InMemoryAssetStore, saved_work: Work
    ) -> None:
        with pytest.raises(AssetNotFoundError):
            DownloadFinishedImage(works, assets).execute(saved_work.id, 1)


class TestGetAsset:
    def test_素材のバイト列を返す(self, assets: InMemoryAssetStore) -> None:
        png = a_png()
        asset = assets.put(png, AssetKind.THUMBNAIL, AssetOrigin.RENDERED)

        assert GetAsset(assets).execute(asset.asset_id) == png

    def test_素材がなければAssetNotFoundError(self, assets: InMemoryAssetStore) -> None:
        missing: UUID = uuid4()

        with pytest.raises(AssetNotFoundError):
            GetAsset(assets).execute(missing)
