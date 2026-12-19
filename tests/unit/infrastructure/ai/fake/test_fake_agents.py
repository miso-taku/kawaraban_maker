"""フェイクAI（APIキーなしで生成を試すための決定的なエージェント）のテスト."""

import io

import pytest
from PIL import Image

from kawaraban_maker.application.ports.reporter import RevisionRequest
from kawaraban_maker.domain.exceptions import EventNotIdentifiedError, InsufficientSourcesError
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium, MediumSpec
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.shared.review_result import QualityItem, ReviewVerdict
from kawaraban_maker.domain.models.work.claim import ClaimKind
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.infrastructure.ai.fake.fake_agents import (
    FAKE_MODEL_NAMES,
    FAKE_PROMPT_VERSIONS,
    FakeEditorInChief,
    FakeHistoricalReviewer,
    FakeHistoryResearcher,
    FakeIllustrator,
    FakeReporter,
)
from tests.fakes.builders import a_finding, a_research, an_editorial_plan

ROLES = {"history_researcher", "editor_in_chief", "reporter", "illustrator", "historical_reviewer"}


def test_役割ごとのモデル名とプロンプトのバージョンを持つ() -> None:
    assert set(FAKE_MODEL_NAMES) == ROLES
    assert set(FAKE_PROMPT_VERSIONS) == ROLES


class TestFakeHistoryResearcher:
    async def test_入力した出来事名で調査結果を返す(self) -> None:
        result = await FakeHistoryResearcher().research(EventQuery("黒船来航"), Medium.KAWARABAN)

        research = result.value
        assert research.official_name == "黒船来航"
        assert research.reporting_point.date.year == 1853
        assert research.wareki_hint is not None
        assert research.wareki_hint.era_name == "嘉永"
        assert len(research.sources) >= 1
        assert research.claims == ()
        assert [u.step for u in result.usages] == [JobStep.RESEARCHING]
        assert result.usages[0].model_name == FAKE_MODEL_NAMES["history_researcher"]

    async def test_存在しない出来事は特定できない(self) -> None:
        with pytest.raises(EventNotIdentifiedError):
            await FakeHistoryResearcher().research(EventQuery("存在しない合戦"), Medium.KAWARABAN)

    async def test_資料不足の出来事は資料が足りない(self) -> None:
        with pytest.raises(InsufficientSourcesError):
            await FakeHistoryResearcher().research(EventQuery("資料不足の事件"), Medium.TATEFUDA)


class TestFakeEditorInChief:
    @pytest.mark.parametrize("medium", list(Medium))
    async def test_媒体に合った編集方針を返す(self, medium: Medium) -> None:
        result = await FakeEditorInChief().plan(a_research(), medium, Publisher.default())

        plan = result.value
        assert plan.medium is medium
        has_direction = plan.illustration_direction is not None
        assert has_direction is MediumSpec.of(medium).has_illustration
        assert [u.step for u in result.usages] == [JobStep.PLANNING]


class TestFakeReporter:
    @pytest.mark.parametrize("medium", list(Medium))
    async def test_媒体仕様の文字数で記事を書き記述を分類する(self, medium: Medium) -> None:
        research = a_research(claims=())

        result = await FakeReporter().write(research, an_editorial_plan(medium))

        written = result.value
        spec = MediumSpec.of(medium)
        assert spec.title_length.contains(len(written.article.title))
        assert spec.body_length.contains(len(written.article.body))
        if spec.headline_length is not None:
            assert written.article.headline is not None
            assert spec.headline_length.contains(len(written.article.headline))
        facts = [c for c in written.claims if c.kind is ClaimKind.FACT]
        assert facts
        assert all(set(c.source_ids) <= {s.source_id for s in research.sources} for c in facts)
        assert [u.step for u in result.usages] == [JobStep.WRITING]

    async def test_対象だけを書き直す(self) -> None:
        reporter = FakeReporter()
        research, plan = a_research(claims=()), an_editorial_plan()
        current = (await reporter.write(research, plan)).value

        revised = (
            await reporter.revise(
                research,
                plan,
                current,
                RevisionRequest(
                    frozenset({ElementKind.HEADLINE}),
                    (a_finding(QualityItem.QA16_WRITING_STYLE, target=ElementKind.HEADLINE),),
                ),
            )
        ).value

        assert revised.article.headline != current.article.headline
        assert revised.article.title == current.article.title
        assert revised.article.body == current.article.body

    async def test_短縮するたびに本文が短くなり下限で止まる(self) -> None:
        reporter = FakeReporter()
        research, plan = a_research(claims=()), an_editorial_plan()
        written = (await reporter.write(research, plan)).value
        lengths = [len(written.article.body)]
        request = RevisionRequest(frozenset({ElementKind.BODY}), shorten=True)

        for _ in range(10):
            written = (await reporter.revise(research, plan, written, request)).value
            lengths.append(len(written.article.body))

        assert lengths[1] < lengths[0]
        assert lengths == sorted(lengths, reverse=True)
        assert lengths[-1] == MediumSpec.of(Medium.KAWARABAN).body_length.minimum

    async def test_書き直しの利用量は修正の工程(self) -> None:
        reporter = FakeReporter()
        research, plan = a_research(claims=()), an_editorial_plan()
        current = (await reporter.write(research, plan)).value

        result = await reporter.revise(
            research, plan, current, RevisionRequest(frozenset({ElementKind.BODY}))
        )

        assert [u.step for u in result.usages] == [JobStep.REVISING]


def _size(png: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(png)) as image:
        return image.size


class TestFakeIllustrator:
    async def test_挿絵を描き文字を描かない指示を残す(self) -> None:
        result = await FakeIllustrator((300, 400)).illustrate(
            an_editorial_plan(), Medium.KAWARABAN, AssetKind.ILLUSTRATION
        )

        assert _size(result.value.png) == (1024, 1024)
        assert "文字" in result.value.prompt
        assert result.usages[0].image_count == 1
        assert result.usages[0].step is JobStep.ILLUSTRATING

    async def test_背景は紙面の大きさで描く(self) -> None:
        result = await FakeIllustrator((300, 400)).illustrate(
            an_editorial_plan(Medium.TATEFUDA), Medium.TATEFUDA, AssetKind.BACKGROUND
        )

        assert _size(result.value.png) == (300, 400)

    async def test_同じ指示なら同じ画像を描く(self) -> None:
        illustrator = FakeIllustrator((300, 400))
        plan = an_editorial_plan()

        first = await illustrator.illustrate(plan, Medium.KAWARABAN, AssetKind.ILLUSTRATION)
        second = await illustrator.illustrate(plan, Medium.KAWARABAN, AssetKind.ILLUSTRATION)

        assert first.value.png == second.value.png

    async def test_描き直しの指摘を指示に含める(self) -> None:
        result = await FakeIllustrator((300, 400)).illustrate(
            an_editorial_plan(), Medium.KAWARABAN, AssetKind.ILLUSTRATION, ("船の数を減らす",)
        )

        assert "船の数を減らす" in result.value.prompt

    async def test_挿絵のない媒体の挿絵は描けない(self) -> None:
        with pytest.raises(ValueError, match="挿絵"):
            await FakeIllustrator((300, 400)).illustrate(
                an_editorial_plan(Medium.TATEFUDA), Medium.TATEFUDA, AssetKind.ILLUSTRATION
            )

    async def test_背景と挿絵以外は描けない(self) -> None:
        with pytest.raises(ValueError, match="種類"):
            await FakeIllustrator((300, 400)).illustrate(
                an_editorial_plan(), Medium.KAWARABAN, AssetKind.COMPOSITE
            )


class TestFakeHistoricalReviewer:
    async def test_原則として合格にする(self) -> None:
        reporter = FakeReporter()
        research = a_research(claims=())
        written = (await reporter.write(research, an_editorial_plan())).value

        result = await FakeHistoricalReviewer().review(research, written, None)

        assert result.value.verdict(60) is ReviewVerdict.PASS
        assert [u.step for u in result.usages] == [JobStep.REVIEWING]

    async def test_要修正を含む出来事は初回だけ本文の修正を求める(self) -> None:
        reviewer = FakeHistoricalReviewer()
        research = (
            await FakeHistoryResearcher().research(EventQuery("要修正の戦い"), Medium.KAWARABAN)
        ).value
        written = (await FakeReporter().write(research, an_editorial_plan())).value

        first = (await reviewer.review(research, written, None)).value
        second = (await reviewer.review(research, written, None)).value

        assert first.verdict(60) is ReviewVerdict.NEEDS_REVISION
        assert first.revision_targets(Medium.KAWARABAN) == {ElementKind.BODY}
        assert second.verdict(60) is ReviewVerdict.PASS
