"""手動編集（UC-06）のテスト."""

from uuid import uuid4

import pytest

from kawaraban_maker.application.dto.edit_requests import EditRequest
from kawaraban_maker.application.errors import (
    InvalidInputError,
    LayoutOverflowError,
    WorkNotFoundError,
)
from kawaraban_maker.application.usecases.edit_version_manually import (
    USER_EDIT_NOTE,
    EditVersionManually,
)
from kawaraban_maker.domain.exceptions import (
    ElementNotInMediumError,
    GenerationAlreadyRunningError,
    VersionNotFoundError,
)
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.claim import ClaimKind
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from tests.fakes.builders import a_new_work_job, a_work
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_typesetter import FakeTypesetter
from tests.fakes.in_memory_asset_store import InMemoryAssetStore
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository


class Env:
    def __init__(
        self,
        medium: Medium = Medium.KAWARABAN,
        overflows: list[frozenset[ElementKind]] | None = None,
    ) -> None:
        self.works = InMemoryWorkRepository()
        self.jobs = InMemoryGenerationJobRepository()
        self.assets = InMemoryAssetStore()
        self.typesetter = FakeTypesetter(overflows=overflows or [])
        self.work = a_work(medium)
        self.works.save(self.work)
        self.usecase = EditVersionManually(
            self.works, self.jobs, self.assets, self.typesetter, FakeClock()
        )

    def request(self, **changes: str | None) -> EditRequest:
        return EditRequest(self.work.id, 1, **changes)

    def saved(self):  # type: ignore[no-untyped-def]
        work = self.works.find_by_id(self.work.id)
        assert work is not None
        return work


class Test成功:
    async def test_見出しだけを書き換えた新バージョンを保存する(self) -> None:
        env = Env()
        base = env.work.version(1)

        view = await env.usecase.execute(env.request(headline="浦賀沖に黒船来たる"))

        assert view.number == 2
        assert view.parent_number == 1
        saved = env.saved()
        assert [v.number for v in saved.versions] == [1, 2]
        new = saved.version(2)
        assert new.article.headline == "浦賀沖に黒船来たる"
        assert new.article.title == base.article.title
        assert new.article.body == base.article.body
        assert new.origin.kind is VersionOriginKind.MANUAL_EDIT
        assert new.origin.changed_elements == {ElementKind.HEADLINE}
        assert new.review is None
        assert saved.version(1) == base

    async def test_書き換えた文章の記述は創作として注記を付ける(self) -> None:
        env = Env()
        base = env.work.version(1)
        before = [c for c in base.research.claims if c.target is ElementKind.TITLE]

        await env.usecase.execute(env.request(body="新しい本文である。" * 20))

        new = env.saved().version(2)
        body_claims = [c for c in new.research.claims if c.target is ElementKind.BODY]
        assert len(body_claims) == 1
        assert body_claims[0].kind is ClaimKind.FICTION
        assert body_claims[0].note == USER_EDIT_NOTE
        assert body_claims[0].text == "新しい本文である。" * 20
        assert [c for c in new.research.claims if c.target is ElementKind.TITLE] == before

    async def test_発行元と発行日の表記を書き換える(self) -> None:
        env = Env()
        base = env.work.version(1)

        await env.usecase.execute(
            env.request(publisher="浦賀報知社", issue_date_text="嘉永六年六月四日")
        )

        new = env.saved().version(2)
        assert new.publisher.name == "浦賀報知社"
        assert new.settings.publisher == new.publisher
        assert new.issue_date.display_text == "嘉永六年六月四日"
        assert new.issue_date.date == base.issue_date.date
        assert new.origin.changed_elements == {ElementKind.PUBLISHER, ElementKind.ISSUE_DATE}
        assert new.research.claims == base.research.claims

    async def test_組版し直した完成画像とサムネイルを保存する(self) -> None:
        env = Env()
        base = env.work.version(1)

        await env.usecase.execute(env.request(title="黒船来たる"))

        new = env.saved().version(2)
        assert len(env.typesetter.requests) == 1
        assert env.typesetter.requests[0].article.title == "黒船来たる"
        assert new.assets.composite.asset_id != base.assets.composite.asset_id
        assert new.assets.thumbnail.asset_id != base.assets.thumbnail.asset_id
        assert env.assets.read(new.assets.composite.asset_id)
        assert new.assets.background == base.assets.background
        assert new.assets.illustration == base.assets.illustration

    async def test_文章は前後の空白も含めてそのまま保持する(self) -> None:
        env = Env()

        await env.usecase.execute(env.request(body="　一行目。\n　二行目。" * 10))

        assert env.saved().version(2).article.body == "　一行目。\n　二行目。" * 10

    async def test_立て札の本文を書き換える(self) -> None:
        env = Env(Medium.TATEFUDA)

        await env.usecase.execute(env.request(body="告。" * 40))

        assert env.saved().version(2).article.body == "告。" * 40


class Test入力エラー:
    @pytest.mark.parametrize("field", ["title", "headline", "body", "publisher", "issue_date_text"])
    async def test_空の入力はその項目のエラー(self, field: str) -> None:
        env = Env()

        with pytest.raises(InvalidInputError) as raised:
            await env.usecase.execute(env.request(**{field: "  "}))

        assert [e.field for e in raised.value.errors] == [field]
        assert len(env.saved().versions) == 1

    async def test_長すぎる本文は本文のエラー(self) -> None:
        env = Env()

        with pytest.raises(InvalidInputError) as raised:
            await env.usecase.execute(env.request(body="あ" * 5000))

        assert raised.value.errors[0].field == "body"

    async def test_長すぎる発行元は発行元のエラー(self) -> None:
        env = Env()

        with pytest.raises(InvalidInputError) as raised:
            await env.usecase.execute(env.request(publisher="あ" * 31))

        assert raised.value.errors[0].field == "publisher"

    async def test_複数の誤りは項目ごとにまとめて返す(self) -> None:
        env = Env()

        with pytest.raises(InvalidInputError) as raised:
            await env.usecase.execute(env.request(title=" ", publisher=" "))

        assert [e.field for e in raised.value.errors] == ["title", "publisher"]

    async def test_変更する項目がなければエラー(self) -> None:
        env = Env()

        with pytest.raises(InvalidInputError) as raised:
            await env.usecase.execute(env.request())

        assert raised.value.errors[0].field == "changes"

    async def test_立て札に見出しは書き換えられない(self) -> None:
        env = Env(Medium.TATEFUDA)

        with pytest.raises(ElementNotInMediumError):
            await env.usecase.execute(env.request(headline="見出し"))

        assert len(env.saved().versions) == 1


class Test失敗しても作品を変えない:
    async def test_組版で収まらなければ保存せず対象の要素を返す(self) -> None:
        env = Env(overflows=[frozenset({ElementKind.BODY})])

        with pytest.raises(LayoutOverflowError) as raised:
            await env.usecase.execute(env.request(body="長い本文。" * 100))

        assert raised.value.elements == {ElementKind.BODY}
        assert len(env.saved().versions) == 1

    async def test_作品がなければ作品が見つからない(self) -> None:
        env = Env()

        with pytest.raises(WorkNotFoundError):
            await env.usecase.execute(EditRequest(uuid4(), 1, title="題"))

    async def test_バージョンがなければバージョンが見つからない(self) -> None:
        env = Env()

        with pytest.raises(VersionNotFoundError):
            await env.usecase.execute(EditRequest(env.work.id, 9, title="題"))

    async def test_別の生成が実行中なら編集できない(self) -> None:
        env = Env()
        env.jobs.save(a_new_work_job())

        with pytest.raises(GenerationAlreadyRunningError):
            await env.usecase.execute(env.request(title="題"))

        assert len(env.saved().versions) == 1
        assert env.typesetter.requests == []


class Test組版中に作品が更新された:
    async def test_最新の版が変わっていれば保存せず競合として拒否する(self) -> None:
        env = Env()
        original = env.typesetter.typeset
        other_ran: list[bool] = []

        async def typeset_and_concurrent_update(request):  # type: ignore[no-untyped-def]
            result = await original(request)
            if not other_ran:
                other_ran.append(True)
                other = EditVersionManually(
                    env.works, env.jobs, env.assets, FakeTypesetter(), FakeClock()
                )
                await other.execute(env.request(body="別の編集。" * 30))
            return result

        env.typesetter.typeset = typeset_and_concurrent_update  # type: ignore[method-assign]

        with pytest.raises(GenerationAlreadyRunningError):
            await env.usecase.execute(env.request(title="題"))

        assert [v.number for v in env.saved().versions] == [1, 2]
