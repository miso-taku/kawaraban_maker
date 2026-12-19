"""作品（集約ルート）のテスト."""

from dataclasses import replace
from uuid import uuid4

import pytest

from kawaraban_maker.domain.exceptions import DomainError, VersionNotFoundError
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind
from kawaraban_maker.domain.models.work.work import Work
from tests.fakes.builders import EVENT_NAME, FIXED_NOW, a_draft, a_work

EVENT = EventQuery(EVENT_NAME)


def _edited(medium: Medium = Medium.KAWARABAN, event_name: str = EVENT_NAME) -> VersionDraft:
    origin = VersionOrigin(VersionOriginKind.MANUAL_EDIT, frozenset({ElementKind.BODY}))
    return a_draft(medium, origin=origin, event_name=event_name)


def _work(medium: Medium = Medium.KAWARABAN) -> Work:
    return a_work(medium)


class TestCreateFromFirstVersion:
    def test_初回バージョンとともに作品を作る(self) -> None:
        draft = a_draft(Medium.TATEFUDA)
        work_id, version_id = uuid4(), uuid4()

        work = Work.create_from_first_version(
            EVENT, draft, FIXED_NOW, work_id=work_id, version_id=version_id
        )

        assert work.id == work_id
        assert work.event_query == EVENT
        assert work.medium is Medium.TATEFUDA
        assert work.created_at == FIXED_NOW
        first = work.latest_version
        assert (first.version_id, first.number, first.parent_number) == (version_id, 1, None)
        assert first.draft == draft
        assert first.saved_at == FIXED_NOW

    def test_識別子を省略すると新しい識別子を振る(self) -> None:
        assert _work().id != _work().id

    def test_由来が新規生成でない下書きの場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="新規生成"):
            Work.create_from_first_version(EVENT, _edited(), FIXED_NOW)

    def test_要組版の下書きの場合DomainErrorになる(self) -> None:
        draft = replace(a_draft(), needs_rendering=True)

        with pytest.raises(DomainError, match="組版"):
            Work.create_from_first_version(EVENT, draft, FIXED_NOW)

    def test_出来事名が下書きの設定と異なる場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="出来事名"):
            Work.create_from_first_version(EventQuery("桜田門外の変"), a_draft(), FIXED_NOW)


class TestVersionLookup:
    def test_番号を指定してバージョンを取得する(self) -> None:
        work = _work()

        assert work.version(1) == work.latest_version

    @pytest.mark.parametrize("number", [0, 2])
    def test_存在しない番号の場合VersionNotFoundErrorになる(self, number: int) -> None:
        with pytest.raises(VersionNotFoundError):
            _work().version(number)

    def test_バージョン一覧は外部から変更できない(self) -> None:
        work = _work()

        versions = work.versions
        copied = list(versions)
        copied.append(copied[0])

        with pytest.raises(AttributeError):
            versions.append(versions[0])  # type: ignore[attr-defined]
        assert len(work.versions) == 1

    @pytest.mark.parametrize("name", ["id", "event_query", "medium", "created_at", "_versions"])
    def test_作品の属性は変更できない(self, name: str) -> None:
        work = _work()

        with pytest.raises(AttributeError):
            setattr(work, name, None)


class TestAddVersion:
    def test_最新番号の次の番号で新しいバージョンを追加する(self) -> None:
        work = _work()
        work.add_version(1, _edited(), FIXED_NOW)
        version_id = uuid4()

        added = work.add_version(1, _edited(), FIXED_NOW, version_id=version_id)

        assert (added.version_id, added.number, added.parent_number) == (version_id, 3, 1)
        assert work.latest_version == added
        assert [v.number for v in work.versions] == [1, 2, 3]

    def test_元バージョンが存在しない場合VersionNotFoundErrorになる(self) -> None:
        with pytest.raises(VersionNotFoundError):
            _work().add_version(2, _edited(), FIXED_NOW)

    def test_媒体が異なる下書きの場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="媒体"):
            _work(Medium.KAWARABAN).add_version(1, _edited(Medium.TATEFUDA), FIXED_NOW)

    def test_出来事名が異なる下書きの場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="出来事名"):
            _work().add_version(1, _edited(event_name="桜田門外の変"), FIXED_NOW)

    def test_要組版の下書きの場合DomainErrorになる(self) -> None:
        draft = replace(_edited(), needs_rendering=True)

        with pytest.raises(DomainError, match="組版"):
            _work().add_version(1, draft, FIXED_NOW)

    def test_新規生成の由来の下書きの場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="新規生成"):
            _work().add_version(1, a_draft(), FIXED_NOW)

    def test_既存のバージョンと識別子が重複する場合DomainErrorになる(self) -> None:
        work = _work()

        with pytest.raises(DomainError, match="識別子"):
            work.add_version(1, _edited(), FIXED_NOW, version_id=work.latest_version.version_id)

    def test_追加に失敗しても作品の状態は変わらない(self) -> None:
        work = _work()
        before = work.versions

        with pytest.raises(DomainError):
            work.add_version(1, a_draft(), FIXED_NOW)

        assert work.versions == before


def _first(medium: Medium = Medium.KAWARABAN, event_name: str = EVENT_NAME) -> Version:
    return Version(uuid4(), 1, None, a_draft(medium, event_name=event_name), FIXED_NOW)


def _derived(number: int, parent: int = 1, medium: Medium = Medium.KAWARABAN) -> Version:
    return Version(uuid4(), number, parent, _edited(medium), FIXED_NOW)


class TestReconstruct:
    def test_保存済みのバージョンから作品を復元する(self) -> None:
        work_id = uuid4()
        versions = [_first(), _derived(2), _derived(3, 2)]

        work = Work.reconstruct(work_id, EVENT, Medium.KAWARABAN, FIXED_NOW, versions)

        assert work.id == work_id
        assert work.versions == tuple(versions)
        assert work.version(3).parent_number == 2

    def test_番号順に並べ替えて復元する(self) -> None:
        first, second = _first(), _derived(2)

        work = Work.reconstruct(uuid4(), EVENT, Medium.KAWARABAN, FIXED_NOW, [second, first])

        assert work.versions == (first, second)

    def test_バージョンが0件の場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="バージョン"):
            Work.reconstruct(uuid4(), EVENT, Medium.KAWARABAN, FIXED_NOW, [])

    def test_番号が連番でない場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="連番"):
            Work.reconstruct(uuid4(), EVENT, Medium.KAWARABAN, FIXED_NOW, [_first(), _derived(3)])

    def test_媒体が作品と異なるバージョンを含む場合DomainErrorになる(self) -> None:
        versions = [_first(Medium.TATEFUDA)]

        with pytest.raises(DomainError, match="媒体"):
            Work.reconstruct(uuid4(), EVENT, Medium.KAWARABAN, FIXED_NOW, versions)

    def test_出来事名が作品と異なるバージョンを含む場合DomainErrorになる(self) -> None:
        versions = [_first(event_name="桜田門外の変")]

        with pytest.raises(DomainError, match="出来事名"):
            Work.reconstruct(uuid4(), EVENT, Medium.KAWARABAN, FIXED_NOW, versions)

    def test_バージョンの識別子が重複する場合DomainErrorになる(self) -> None:
        first = _first()
        duplicate = replace(_derived(2), version_id=first.version_id)

        with pytest.raises(DomainError, match="識別子"):
            Work.reconstruct(uuid4(), EVENT, Medium.KAWARABAN, FIXED_NOW, [first, duplicate])

    def test_コンストラクタを直接呼んでも同じ検証を通る(self) -> None:
        with pytest.raises(DomainError, match="バージョン"):
            Work(uuid4(), EVENT, Medium.KAWARABAN, FIXED_NOW, [])


class TestWorkIdentity:
    def test_識別子が同じなら等しい(self) -> None:
        work_id = uuid4()

        first = Work.create_from_first_version(EVENT, a_draft(), FIXED_NOW, work_id=work_id)
        second = Work.create_from_first_version(EVENT, a_draft(), FIXED_NOW, work_id=work_id)

        assert first == second
        assert hash(first) == hash(second)

    def test_識別子が異なれば等しくない(self) -> None:
        assert _work() != _work()

    def test_作品以外とは等しくない(self) -> None:
        assert _work() != "work"


class TestVersionById:
    def test_バージョンIDで取得する(self) -> None:
        work = _work()
        version = work.version(1)

        assert work.version_by_id(version.version_id) == version

    def test_存在しないIDの場合VersionNotFoundErrorになる(self) -> None:
        with pytest.raises(VersionNotFoundError):
            _work().version_by_id(uuid4())
