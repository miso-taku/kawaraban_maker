"""バージョンのテスト."""

from dataclasses import FrozenInstanceError, replace
from uuid import UUID, uuid4

import pytest

from kawaraban_maker.domain.exceptions import DomainError
from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind
from tests.fakes.builders import FIXED_NOW, a_draft

EDIT_ORIGIN = VersionOrigin(VersionOriginKind.MANUAL_EDIT, frozenset({ElementKind.BODY}))


def _version(
    number: int = 1,
    parent_number: int | None = None,
    draft: VersionDraft | None = None,
    version_id: UUID | None = None,
) -> Version:
    return Version(version_id or uuid4(), number, parent_number, draft or a_draft(), FIXED_NOW)


def _edited_draft() -> VersionDraft:
    return a_draft(origin=EDIT_ORIGIN)


class TestVersionInvariants:
    def test_初回バージョンを作れる(self) -> None:
        draft = a_draft()

        version = _version(draft=draft)

        assert version.number == 1
        assert version.parent_number is None
        assert version.article == draft.article
        assert version.origin == draft.origin
        assert version.medium is draft.medium

    def test_元バージョンを持つ派生バージョンを作れる(self) -> None:
        version = _version(3, 2, _edited_draft())

        assert version.parent_number == 2

    def test_番号が1未満の場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="番号"):
            _version(0)

    def test_新規生成の由来で番号が1でない場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="新規生成"):
            _version(2, 1)

    def test_新規生成の由来で元バージョンを持つ場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="新規生成"):
            _version(1, 1)

    def test_新規生成以外の由来で元バージョンがない場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="元バージョン"):
            _version(2, None, _edited_draft())

    def test_番号1が新規生成以外の由来の場合DomainErrorになる(self) -> None:
        with pytest.raises(DomainError, match="新規生成"):
            _version(1, None, _edited_draft())

    @pytest.mark.parametrize("parent", [2, 3])
    def test_元バージョンの番号が自分以上の場合DomainErrorになる(self, parent: int) -> None:
        with pytest.raises(DomainError, match="元バージョン"):
            _version(2, parent, _edited_draft())

    def test_要組版の下書きからは作れない(self) -> None:
        draft = replace(_edited_draft(), needs_rendering=True)

        with pytest.raises(DomainError, match="組版"):
            _version(2, 1, draft)


class TestVersionIdentity:
    def test_識別子が同じなら等しい(self) -> None:
        version_id = uuid4()

        first = _version(version_id=version_id)
        second = _version(version_id=version_id)

        assert first == second
        assert hash(first) == hash(second)

    def test_識別子が異なれば内容が同じでも等しくない(self) -> None:
        draft = a_draft()

        assert _version(draft=draft) != _version(draft=draft)

    def test_バージョン以外とは等しくない(self) -> None:
        assert _version() != "version"

    def test_保存後は変更できない(self) -> None:
        version = _version()

        with pytest.raises(FrozenInstanceError):
            version.number = 2  # type: ignore[misc]


def test_下書きの中身をバージョンの属性として参照できる() -> None:
    draft = a_draft()

    version = _version(draft=draft)

    assert (
        version.publisher,
        version.issue_date,
        version.research,
        version.assets,
        version.review,
        version.settings,
    ) == (
        draft.publisher,
        draft.issue_date,
        draft.research,
        draft.assets,
        draft.review,
        draft.settings,
    )
