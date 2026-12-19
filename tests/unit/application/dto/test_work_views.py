"""作品・バージョンの表示内容（work_views）のテスト."""

from dataclasses import replace

from kawaraban_maker.application.dto.work_views import WorkVersionView, WorkView
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind
from kawaraban_maker.domain.models.work.work import Work
from tests.fakes.builders import FIXED_NOW, a_draft, a_work


def _work_with_regeneration() -> Work:
    work = a_work()
    origin = VersionOrigin(
        VersionOriginKind.REGENERATION, frozenset({ElementKind.HEADLINE}), "もっと驚きを込めて"
    )
    draft = replace(a_draft(origin=origin), review=None)
    work.add_version(1, draft, FIXED_NOW.replace(hour=13))
    return work


class TestWorkView:
    def test_作品の基本情報とバージョン一覧を返す(self) -> None:
        work = _work_with_regeneration()

        view = WorkView.of(work)

        assert view.work_id == work.id
        assert view.event_query == "黒船来航"
        assert view.medium == "kawaraban"
        assert view.created_at == work.created_at
        assert [(v.number, v.parent_number, v.origin_kind) for v in view.versions] == [
            (1, None, "initial"),
            (2, 1, "regeneration"),
        ]
        assert view.versions[1].saved_at == FIXED_NOW.replace(hour=13)


class TestWorkVersionView:
    def test_瓦版のバージョンの内容を返す(self) -> None:
        work = a_work()
        version = work.version(1)

        view = WorkVersionView.of(work, version)

        assert view.work_id == work.id
        assert view.number == 1
        assert view.parent_number is None
        assert view.medium == "kawaraban"
        assert view.article.title == "黒船来航"
        assert view.article.headline == "浦賀沖に異国船"
        assert view.publisher == version.publisher.name
        assert view.issue_date.display_text == "嘉永六年六月三日"
        assert view.issue_date.precision == "day"
        assert view.review_performed is True
        assert view.saved_at == FIXED_NOW

    def test_画像素材の識別子を返す(self) -> None:
        work = a_work()
        assets = work.version(1).assets

        images = WorkVersionView.of(work, work.version(1)).images

        assert images.composite_id == assets.composite.asset_id
        assert images.thumbnail_id == assets.thumbnail.asset_id
        assert images.background_id == assets.background.asset_id
        assert assets.illustration is not None
        assert images.illustration_id == assets.illustration.asset_id

    def test_立て札は見出しと挿絵がない(self) -> None:
        work = a_work(Medium.TATEFUDA)

        view = WorkVersionView.of(work, work.version(1))

        assert view.medium == "tatefuda"
        assert view.article.headline is None
        assert view.images.illustration_id is None

    def test_考証をしていないバージョンは考証済みでない(self) -> None:
        work = _work_with_regeneration()

        view = WorkVersionView.of(work, work.version(2))

        assert view.review_performed is False

    def test_由来と元バージョンと全バージョンの一覧を返す(self) -> None:
        work = _work_with_regeneration()

        view = WorkVersionView.of(work, work.version(2))

        assert view.parent_number == 1
        assert view.origin.kind == "regeneration"
        assert view.origin.changed_elements == ("headline",)
        assert view.origin.instruction == "もっと驚きを込めて"
        assert [v.number for v in view.versions] == [1, 2]

    def test_新規生成の由来は全構成要素を変更対象にする(self) -> None:
        work = a_work()

        origin = WorkVersionView.of(work, work.version(1)).origin

        assert origin.kind == "initial"
        assert origin.changed_elements == (
            "background",
            "body",
            "headline",
            "illustration",
            "issue_date",
            "publisher",
            "title",
        )
        assert origin.instruction is None
