"""VersionDraftFactory（元バージョンから下書きを作るドメインサービス）のテスト."""

import pytest

from kawaraban_maker.domain.exceptions import DomainError, ElementNotInMediumError
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.version_draft import ElementChanges
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.services.version_draft_factory import VersionDraftFactory
from tests.fakes.builders import a_settings, a_work, an_asset

NEW_BODY = "改めて記す。浦賀沖に黒船あらわれ、江戸の町は大騒ぎとなれり。" * 6
EDIT = VersionOriginKind.MANUAL_EDIT
REGEN = VersionOriginKind.REGENERATION


def _base(medium: Medium = Medium.KAWARABAN) -> Version:
    return a_work(medium).latest_version


class TestElementReplacement:
    def test_本文だけを差し替えそれ以外は元バージョンから引き継ぐ(self) -> None:
        base = _base()

        draft = VersionDraftFactory().derive(base, ElementChanges(body=NEW_BODY), EDIT)

        assert draft.article.body == NEW_BODY
        assert draft.article.title == base.article.title
        assert draft.article.headline == base.article.headline
        assert draft.publisher == base.publisher
        assert draft.issue_date == base.issue_date
        assert draft.assets.background == base.assets.background
        assert draft.assets.illustration == base.assets.illustration
        assert draft.research.sources == base.research.sources

    def test_表題と見出しを差し替える(self) -> None:
        draft = VersionDraftFactory().derive(
            _base(), ElementChanges(title="新表題", headline="新見出し"), EDIT
        )

        assert (draft.article.title, draft.article.headline) == ("新表題", "新見出し")

    def test_発行日の表記だけを差し替え基準日は引き継ぐ(self) -> None:
        base = _base()

        draft = VersionDraftFactory().derive(
            base, ElementChanges(issue_date_text="嘉永六年六月四日"), EDIT
        )

        assert draft.issue_date.display_text == "嘉永六年六月四日"
        assert draft.issue_date.date == base.issue_date.date

    def test_発行元を変更すると生成設定の発行元も変わる(self) -> None:
        publisher = Publisher("瓦版屋")

        draft = VersionDraftFactory().derive(_base(), ElementChanges(publisher=publisher), EDIT)

        assert draft.publisher == publisher
        assert draft.settings.publisher == publisher

    def test_背景と挿絵を差し替える(self) -> None:
        background = an_asset(AssetKind.BACKGROUND, AssetOrigin.USER_UPLOADED)
        illustration = an_asset(AssetKind.ILLUSTRATION, AssetOrigin.USER_UPLOADED)

        draft = VersionDraftFactory().derive(
            _base(),
            ElementChanges(background=background, illustration=illustration),
            VersionOriginKind.IMAGE_REPLACEMENT,
        )

        assert draft.assets.background == background
        assert draft.assets.illustration == illustration

    @pytest.mark.parametrize(
        "changes",
        [
            ElementChanges(headline="見出し"),
            ElementChanges(illustration=an_asset(AssetKind.ILLUSTRATION)),
        ],
    )
    def test_媒体仕様にない構成要素の変更はElementNotInMediumErrorになる(
        self, changes: ElementChanges
    ) -> None:
        with pytest.raises(ElementNotInMediumError):
            VersionDraftFactory().derive(_base(Medium.TATEFUDA), changes, EDIT)

    def test_新規生成の由来では派生できない(self) -> None:
        with pytest.raises(DomainError, match="新規生成"):
            VersionDraftFactory().derive(
                _base(), ElementChanges(body=NEW_BODY), VersionOriginKind.INITIAL
            )


class TestClaims:
    def test_変更した文章の構成要素の記述だけを置き換えほかは引き継ぐ(self) -> None:
        base = _base()
        new_claim = Claim("ユーザーが書いた本文", ClaimKind.FICTION, ElementKind.BODY)

        draft = VersionDraftFactory().derive(
            base, ElementChanges(body=NEW_BODY, claims=(new_claim,)), EDIT
        )

        kept = tuple(c for c in base.research.claims if c.target is not ElementKind.BODY)
        assert draft.research.claims == (*kept, new_claim)

    def test_文章以外の変更では記述を変えない(self) -> None:
        base = _base()

        draft = VersionDraftFactory().derive(
            base, ElementChanges(publisher=Publisher("瓦版屋")), EDIT
        )

        assert draft.research.claims == base.research.claims


class TestDerivedDraftState:
    def test_派生した下書きは考証結果を持たず要組版になる(self) -> None:
        draft = VersionDraftFactory().derive(_base(), ElementChanges(body=NEW_BODY), EDIT)

        assert draft.review is None
        assert draft.needs_rendering is True

    def test_由来に種類と変更した構成要素と追加指示を記録する(self) -> None:
        draft = VersionDraftFactory().derive(
            _base(), ElementChanges(body=NEW_BODY), REGEN, instruction="もっと簡潔に"
        )

        assert draft.origin.kind is REGEN
        assert draft.origin.changed_elements == frozenset({ElementKind.BODY})
        assert draft.origin.instruction == "もっと簡潔に"

    def test_生成設定は元バージョンの設定の追加指示を置き換えたものになる(self) -> None:
        base = _base()

        draft = VersionDraftFactory().derive(
            base, ElementChanges(body=NEW_BODY), REGEN, instruction="もっと簡潔に"
        )

        assert draft.settings.additional_instruction == "もっと簡潔に"
        assert draft.settings.model_names == base.settings.model_names

    def test_生成設定を渡した場合はその設定に発行元を合わせて使う(self) -> None:
        settings = a_settings(publisher=Publisher("別の発行元")).with_instruction("新しい設定")
        publisher = Publisher("瓦版屋")

        draft = VersionDraftFactory().derive(
            _base(), ElementChanges(publisher=publisher), EDIT, settings=settings
        )

        assert draft.settings.additional_instruction == "新しい設定"
        assert draft.settings.publisher == publisher

    def test_組版済みにすれば作品に追加できる(self) -> None:
        work = a_work()
        draft = VersionDraftFactory().derive(
            work.latest_version, ElementChanges(body=NEW_BODY), EDIT
        )
        rendered = draft.with_rendered(an_asset(AssetKind.COMPOSITE), an_asset(AssetKind.THUMBNAIL))

        added = work.add_version(1, rendered, work.created_at)

        assert added.article.body == NEW_BODY


class TestInstructionConsistency:
    def test_生成設定を渡した場合は由来の追加指示も設定の追加指示になる(self) -> None:
        settings = a_settings(instruction="設定の指示")

        draft = VersionDraftFactory().derive(
            _base(), ElementChanges(body=NEW_BODY), REGEN, settings=settings
        )

        assert draft.origin.instruction == "設定の指示"
        assert draft.settings.additional_instruction == "設定の指示"

    def test_生成設定と同じ追加指示を渡した場合は受け付ける(self) -> None:
        settings = a_settings(instruction="同じ指示")

        draft = VersionDraftFactory().derive(
            _base(), ElementChanges(body=NEW_BODY), REGEN, " 同じ指示 ", settings
        )

        assert draft.origin.instruction == "同じ指示"

    def test_生成設定と異なる追加指示を渡した場合DomainErrorになる(self) -> None:
        settings = a_settings(instruction="設定の指示")

        with pytest.raises(DomainError, match="追加指示"):
            VersionDraftFactory().derive(
                _base(), ElementChanges(body=NEW_BODY), REGEN, "別の指示", settings
            )
