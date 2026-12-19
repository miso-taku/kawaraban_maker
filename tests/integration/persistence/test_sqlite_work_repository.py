"""SQLiteの作品リポジトリのテスト."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest

from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.historical_research import LaterDevelopment
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.models.work.issue_date import IssueDate
from kawaraban_maker.domain.models.work.source import Source
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.version_draft import ElementChanges, VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.domain.repositories.work_repository import WorkRepository
from kawaraban_maker.domain.services.version_draft_factory import VersionDraftFactory
from kawaraban_maker.infrastructure.persistence.connection import SqliteDatabase
from kawaraban_maker.infrastructure.persistence.sqlite_work_repository import (
    SqliteWorkRepository,
)
from tests.fakes.builders import (
    EVENT_NAME,
    FIXED_NOW,
    KAWARABAN_BODY,
    a_draft,
    a_research,
    a_settings,
    a_source,
    a_work,
    an_asset,
)
from tests.unit.domain.repositories.work_repository_contract import WorkRepositoryContract


class TestSqliteWorkRepositoryContract(WorkRepositoryContract):
    @pytest.fixture
    def repository(self, migrated_database: SqliteDatabase) -> WorkRepository:
        return SqliteWorkRepository(migrated_database)


@pytest.fixture
def repository(migrated_database: SqliteDatabase) -> SqliteWorkRepository:
    return SqliteWorkRepository(migrated_database)


def _count(database: SqliteDatabase, table: str) -> int:
    with database.transaction() as conn:
        count: int = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return count


def _rich_draft() -> VersionDraft:
    """省略可能な値をすべて持つ下書き（後世の情報・和暦・不確実性・考証なし・追加指示）."""
    first, second = a_source(), replace(a_source(), url=None, title="異国船の図")
    claims = (
        Claim(
            "浦賀沖に来航", ClaimKind.FACT, ElementKind.BODY, (first.source_id, second.source_id)
        ),
        Claim("人々は大いに驚いた", ClaimKind.INFERENCE, ElementKind.BODY, note="時代背景から"),
        Claim("黒船来航", ClaimKind.FICTION, ElementKind.TITLE),
    )
    research = replace(
        a_research(claims=claims, sources=(first, second)),
        uncertainties=("来航の時刻に諸説あり", "隻数の記録が分かれる"),
        later_developments=(
            LaterDevelopment(
                "翌年に日米和親条約",
                HistoricalDate(1854, DatePrecision.MONTH, 3),
                (first.source_id,),
            ),
        ),
        wareki_hint=WarekiDate("嘉永", 6, 6, 3),
    )
    draft = a_draft()
    return replace(
        draft,
        research=research,
        review=None,
        settings=a_settings(instruction="江戸っ子の語り口で"),
        issue_date=IssueDate(HistoricalDate(1853, DatePrecision.MONTH, 7), "嘉永六年六月"),
        assets=replace(
            draft.assets,
            background=an_asset(AssetKind.BACKGROUND, AssetOrigin.TEMPLATE_DEFAULT),
            illustration=replace(an_asset(AssetKind.ILLUSTRATION), prompt="黒船の絵"),
        ),
    )


def _work_from(draft: VersionDraft) -> Work:
    return Work.create_from_first_version(EventQuery(EVENT_NAME), draft, FIXED_NOW)


def _second_draft(work: Work) -> VersionDraft:
    return (
        VersionDraftFactory()
        .derive(
            work.latest_version,
            ElementChanges(body=KAWARABAN_BODY[:-1]),
            VersionOriginKind.REGENERATION,
            instruction="もっと短く",
        )
        .with_rendered(an_asset(AssetKind.COMPOSITE), an_asset(AssetKind.THUMBNAIL))
    )


def test_省略可能な値をすべて持つバージョンを往復できる(
    repository: SqliteWorkRepository,
) -> None:
    work = _work_from(_rich_draft())

    repository.save(work)

    found = repository.find_by_id(work.id)
    assert found is not None
    assert found.latest_version.draft == work.latest_version.draft
    assert found.created_at == work.created_at
    assert found.latest_version.saved_at == FIXED_NOW


def test_立て札の作品を往復できる(repository: SqliteWorkRepository) -> None:
    work = a_work(Medium.TATEFUDA)

    repository.save(work)

    found = repository.find_by_id(work.id)
    assert found is not None
    assert found.medium is Medium.TATEFUDA
    assert found.latest_version.draft == work.latest_version.draft


def test_部分再生成のバージョンの由来と元バージョンを往復できる(
    repository: SqliteWorkRepository,
) -> None:
    work = a_work()
    work.add_version(1, _second_draft(work), FIXED_NOW + timedelta(minutes=5))

    repository.save(work)

    found = repository.find_by_id(work.id)
    assert found is not None
    assert found.version(2).parent_number == 1
    assert found.version(2).draft == work.version(2).draft
    assert found.version(2).saved_at == FIXED_NOW + timedelta(minutes=5)


def test_複数のバージョンが使う素材は1行だけ保存する(
    repository: SqliteWorkRepository, migrated_database: SqliteDatabase
) -> None:
    work = a_work()
    work.add_version(1, _second_draft(work), FIXED_NOW)

    repository.save(work)

    # 背景・挿絵は共有、完成画像・サムネイルはバージョンごと
    assert _count(migrated_database, "image_assets") == 6
    assert _count(migrated_database, "version_assets") == 8


def test_保存済みのバージョンは保存し直しても変わらない(
    repository: SqliteWorkRepository,
) -> None:
    work = a_work()
    repository.save(work)
    original = work.latest_version
    tampered = Version(
        original.version_id, 1, None, replace(original.draft, review=None), original.saved_at
    )

    repository.save(
        Work.reconstruct(work.id, work.event_query, work.medium, work.created_at, [tampered])
    )

    found = repository.find_by_id(work.id)
    assert found is not None
    assert found.latest_version.review == original.review


def test_保存の途中で失敗すると何も保存しない(
    repository: SqliteWorkRepository, migrated_database: SqliteDatabase
) -> None:
    with migrated_database.transaction() as conn:
        conn.execute("DROP TABLE reviews")

    with pytest.raises(Exception, match="reviews"):
        repository.save(a_work())

    assert _count(migrated_database, "works") == 0
    assert _count(migrated_database, "versions") == 0


def test_削除しても素材の行は残す(
    repository: SqliteWorkRepository, migrated_database: SqliteDatabase
) -> None:
    work = a_work()
    repository.save(work)

    repository.delete(work.id)

    assert _count(migrated_database, "versions") == 0
    assert _count(migrated_database, "image_assets") == 4


def test_別のインスタンスからも読める(migrated_database: SqliteDatabase) -> None:
    work = a_work()
    SqliteWorkRepository(migrated_database).save(work)

    found = SqliteWorkRepository(migrated_database).find_by_id(work.id)

    assert found is not None
    assert found.versions == work.versions


def test_未登録の作品を削除しても他の作品は残る(
    repository: SqliteWorkRepository,
) -> None:
    work = a_work()
    repository.save(work)

    repository.delete(uuid4())

    assert repository.find_by_id(work.id) is not None


def test_参考資料と記述の順序を保つ(repository: SqliteWorkRepository) -> None:
    sources = tuple(replace(a_source(), title=f"資料{i}") for i in range(5))
    claims = tuple(
        Claim(f"記述{i}", ClaimKind.FACT, ElementKind.BODY, (sources[4 - i].source_id,))
        for i in range(5)
    )
    work = _work_from(replace(a_draft(), research=a_research(claims=claims, sources=sources)))

    repository.save(work)

    found = repository.find_by_id(work.id)
    assert found is not None
    assert found.latest_version.research.sources == sources
    assert found.latest_version.research.claims == claims


def test_URLなしの参考資料を往復できる(repository: SqliteWorkRepository) -> None:
    source = Source(uuid4(), "古文書", "文書館", None, FIXED_NOW, "抜粋")
    research = a_research(
        claims=(Claim("来航", ClaimKind.FACT, ElementKind.BODY, (source.source_id,)),),
        sources=(source,),
    )
    work = _work_from(replace(a_draft(), research=research))

    repository.save(work)

    found = repository.find_by_id(work.id)
    assert found is not None
    assert found.latest_version.research.sources == (source,)
