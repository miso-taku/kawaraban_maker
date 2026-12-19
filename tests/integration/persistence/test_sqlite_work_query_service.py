"""作品一覧の読み取りモデル（SqliteWorkQueryService）のテスト."""

from dataclasses import replace
from datetime import timedelta

import pytest

from kawaraban_maker.application.ports.work_query_service import WorkSummary
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.domain.models.work.version_draft import ElementChanges
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.domain.services.version_draft_factory import VersionDraftFactory
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.sqlite_work_query_service import (
    SqliteWorkQueryService,
)
from kawaraban_maker.infrastructure.persistence.sqlite_work_repository import (
    SqliteWorkRepository,
)
from tests.fakes.builders import FIXED_NOW, a_draft, a_research, an_asset


class Catalog:
    """作品を保存して一覧を引くための補助."""

    def __init__(self, database: SqliteDatabase) -> None:
        self.repository = SqliteWorkRepository(database)
        self.service = SqliteWorkQueryService(database)

    def add(
        self,
        event_name: str,
        minutes: int,
        medium: Medium = Medium.KAWARABAN,
        official_name: str = "黒船来航",
    ) -> Work:
        draft = replace(
            a_draft(medium, event_name=event_name),
            research=replace(a_research(), official_name=official_name),
        )
        work = Work.create_from_first_version(
            EventQuery(event_name), draft, FIXED_NOW + timedelta(minutes=minutes)
        )
        self.repository.save(work)
        return work


@pytest.fixture
def catalog(migrated_database: SqliteDatabase) -> Catalog:
    return Catalog(migrated_database)


def _names(summaries: list[WorkSummary]) -> list[str]:
    return [summary.event_query for summary in summaries]


def test_作品がなければ空のリストを返す(catalog: Catalog) -> None:
    assert catalog.service.list_summaries() == []


def test_作品の行は最新バージョンの値を持つ(catalog: Catalog) -> None:
    work = catalog.add("黒船来航", 0)
    draft = (
        VersionDraftFactory()
        .derive(
            work.latest_version,
            ElementChanges(issue_date_text="嘉永六年"),
            VersionOriginKind.MANUAL_EDIT,
        )
        .with_rendered(an_asset(AssetKind.COMPOSITE), an_asset(AssetKind.THUMBNAIL))
    )
    latest = work.add_version(1, draft, FIXED_NOW + timedelta(hours=1))
    catalog.repository.save(work)

    assert catalog.service.list_summaries() == [
        WorkSummary(
            work_id=work.id,
            event_query="黒船来航",
            official_name="黒船来航",
            medium=Medium.KAWARABAN,
            issue_date_text="嘉永六年",
            latest_version_number=2,
            thumbnail_asset_id=latest.assets.thumbnail.asset_id,
            created_at=FIXED_NOW,
        )
    ]


def test_既定は生成日時の新しい順(catalog: Catalog) -> None:
    for name, minutes in (("A", 1), ("B", 3), ("C", 2)):
        catalog.add(name, minutes)

    assert _names(catalog.service.list_summaries()) == ["B", "C", "A"]
    assert _names(catalog.service.list_summaries(newest_first=False)) == ["A", "C", "B"]


def test_媒体で絞り込める(catalog: Catalog) -> None:
    catalog.add("瓦版", 0)
    catalog.add("立て札", 1, Medium.TATEFUDA)

    assert _names(catalog.service.list_summaries(medium=Medium.TATEFUDA)) == ["立て札"]


def test_キーワードは出来事名と正式名称の部分一致で絞り込む(catalog: Catalog) -> None:
    catalog.add("黒船", 0, official_name="ペリー来航")
    catalog.add("桜田門外の変", 1, official_name="井伊直弼暗殺")
    catalog.add("本能寺の変", 2, official_name="本能寺の変")

    assert _names(catalog.service.list_summaries(keyword="ペリー")) == ["黒船"]
    assert _names(catalog.service.list_summaries(keyword="の変")) == ["本能寺の変", "桜田門外の変"]


def test_キーワードの記号は文字として扱う(catalog: Catalog) -> None:
    catalog.add("100%の作品", 0)
    catalog.add("100円の作品", 1)

    assert _names(catalog.service.list_summaries(keyword="100%")) == ["100%の作品"]
    assert _names(catalog.service.list_summaries(keyword="_")) == []


def test_空白だけのキーワードは指定なしと同じ(catalog: Catalog) -> None:
    catalog.add("A", 0)

    assert _names(catalog.service.list_summaries(keyword="  ")) == ["A"]


def test_limitとoffsetでページングできる(catalog: Catalog) -> None:
    for minutes, name in enumerate("ABCDE"):
        catalog.add(name, minutes)

    assert _names(catalog.service.list_summaries(limit=2)) == ["E", "D"]
    assert _names(catalog.service.list_summaries(limit=2, offset=2)) == ["C", "B"]
    assert _names(catalog.service.list_summaries(limit=2, offset=5)) == []


@pytest.mark.parametrize(("limit", "offset"), [(0, 0), (1, -1)])
def test_limitは1以上でoffsetは0以上(catalog: Catalog, limit: int, offset: int) -> None:
    with pytest.raises(ValueError):
        catalog.service.list_summaries(limit=limit, offset=offset)
