"""部分再生成のワークフローのテスト. フェイクAIと Fake の組版（ブラウザなし）で動かす."""

import pytest

from kawaraban_maker.application.errors import WorkNotFoundError
from kawaraban_maker.application.ports.agent_result import AgentResult
from kawaraban_maker.application.ports.generation_workflow import GenerationFailedError
from kawaraban_maker.application.ports.illustrator import GeneratedImage
from kawaraban_maker.application.ports.reporter import RevisionRequest, WrittenArticle
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStep
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.claim import ClaimKind
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.infrastructure.ai.fake.fake_agents import FakeIllustrator, FakeReporter
from tests.fakes.builders import FIXED_NOW
from tests.unit.infrastructure.workflow.test_pydantic_graph_workflow import PAGE_SIZE, Harness


class RecordingReporter(FakeReporter):
    def __init__(self) -> None:
        self.requests: list[RevisionRequest] = []
        self.plans: list[EditorialPlan] = []

    async def revise(
        self,
        research: HistoricalResearch,
        plan: EditorialPlan,
        current: WrittenArticle,
        request: RevisionRequest,
    ) -> AgentResult[WrittenArticle]:
        self.requests.append(request)
        self.plans.append(plan)
        return await super().revise(research, plan, current, request)


class RecordingIllustrator(FakeIllustrator):
    def __init__(self) -> None:
        super().__init__(PAGE_SIZE)
        self.calls: list[tuple[AssetKind, tuple[str, ...]]] = []
        self.plans: list[EditorialPlan] = []

    async def illustrate(
        self,
        plan: EditorialPlan,
        medium: Medium,
        kind: AssetKind,
        feedback: tuple[str, ...] = (),
    ) -> AgentResult[GeneratedImage]:
        self.calls.append((kind, feedback))
        self.plans.append(plan)
        return await super().illustrate(plan, medium, kind, feedback)


async def _work(harness: Harness, medium: Medium = Medium.KAWARABAN) -> Work:
    """新規生成の結果から作った、初回バージョンだけの作品."""
    draft = await harness.workflow.run(harness.job(medium))
    work = Work.create_from_first_version(draft.settings.event_query, draft, FIXED_NOW)
    harness.works.save(work)
    return work


def _regeneration(
    harness: Harness,
    work: Work,
    element: ElementKind,
    instruction: str | None = "もっと驚きを込めて",
) -> GenerationJob:
    kind = JobKind.TEXT_REGENERATION if element.is_text else JobKind.IMAGE_REGENERATION
    base = work.version(1)
    job = GenerationJob.create_regeneration(
        kind,
        base.settings.with_instruction(instruction),
        work.id,
        base.version_id,
        (element,),
        FIXED_NOW,
    )
    job.start(FIXED_NOW)
    harness.jobs.save(job)
    return job


class Test文章の再生成:
    async def test_対象の文章だけを差し替え他は引き継ぐ(self) -> None:
        harness = Harness()
        work = await _work(harness)
        base = work.version(1)
        job = _regeneration(harness, work, ElementKind.BODY)

        draft = await harness.workflow.run(job)

        assert draft.origin.kind is VersionOriginKind.REGENERATION
        assert draft.origin.changed_elements == {ElementKind.BODY}
        assert draft.origin.instruction == "もっと驚きを込めて"
        assert draft.article.body != base.article.body
        assert draft.article.title == base.article.title
        assert draft.article.headline == base.article.headline
        assert draft.publisher == base.publisher
        assert draft.issue_date == base.issue_date
        assert draft.assets.background == base.assets.background
        assert draft.assets.illustration == base.assets.illustration

    async def test_組版し直した完成画像とサムネイルで要組版でなく考証は持たない(self) -> None:
        harness = Harness()
        work = await _work(harness)
        base = work.version(1)

        draft = await harness.workflow.run(_regeneration(harness, work, ElementKind.TITLE))

        assert not draft.needs_rendering
        assert draft.review is None
        assert draft.assets.composite.asset_id != base.assets.composite.asset_id
        assert draft.assets.thumbnail.asset_id != base.assets.thumbnail.asset_id
        assert harness.assets.read(draft.assets.composite.asset_id)
        assert draft.assets.composite.origin is AssetOrigin.RENDERED

    async def test_記述は変えた要素の分だけ置き換える(self) -> None:
        harness = Harness()
        work = await _work(harness)
        base = work.version(1)

        draft = await harness.workflow.run(_regeneration(harness, work, ElementKind.TITLE))

        def of(version_claims, target):  # type: ignore[no-untyped-def]
            return [c for c in version_claims if c.target is target]

        assert of(draft.research.claims, ElementKind.BODY) == of(
            base.research.claims, ElementKind.BODY
        )
        assert of(draft.research.claims, ElementKind.TITLE)[0].text == draft.article.title

    async def test_記者に追加指示と元の記事から復元した編集方針を渡す(self) -> None:
        reporter = RecordingReporter()
        harness = Harness(reporter=reporter)
        work = await _work(harness)
        base = work.version(1)

        await harness.workflow.run(_regeneration(harness, work, ElementKind.HEADLINE))

        [request] = reporter.requests
        assert request.targets == {ElementKind.HEADLINE}
        assert request.instruction == "もっと驚きを込めて"
        assert not request.shorten
        [plan] = reporter.plans
        assert plan.medium is Medium.KAWARABAN
        facts = tuple(c.text for c in base.research.claims if c.kind is ClaimKind.FACT)
        assert plan.key_facts == facts
        assert plan.illustration_direction

    async def test_追加指示がなければ指示なしで渡す(self) -> None:
        reporter = RecordingReporter()
        harness = Harness(reporter=reporter)
        work = await _work(harness)

        await harness.workflow.run(_regeneration(harness, work, ElementKind.BODY, None))

        assert reporter.requests[0].instruction is None

    async def test_立て札の本文も再生成できる(self) -> None:
        harness = Harness()
        work = await _work(harness, Medium.TATEFUDA)

        draft = await harness.workflow.run(_regeneration(harness, work, ElementKind.BODY))

        assert draft.medium is Medium.TATEFUDA
        assert draft.assets.illustration is None
        assert draft.article.body != work.version(1).article.body

    async def test_工程と利用量を記録する(self) -> None:
        harness = Harness()
        work = await _work(harness)
        job = _regeneration(harness, work, ElementKind.BODY)

        await harness.workflow.run(job)

        saved = harness.saved(job)
        assert saved.completed_steps == (JobStep.WRITING,)
        assert saved.current_step is JobStep.TYPESETTING
        assert [u.step for u in saved.usages] == [JobStep.WRITING]


class Test画像の再生成:
    async def test_背景だけを新しい素材にする(self) -> None:
        illustrator = RecordingIllustrator()
        harness = Harness(illustrator=illustrator)
        work = await _work(harness)
        base = work.version(1)
        illustrator.calls.clear()

        draft = await harness.workflow.run(_regeneration(harness, work, ElementKind.BACKGROUND))

        assert illustrator.calls == [(AssetKind.BACKGROUND, ("もっと驚きを込めて",))]
        assert draft.assets.background.asset_id != base.assets.background.asset_id
        assert draft.assets.background.origin is AssetOrigin.AI_GENERATED
        assert draft.assets.illustration == base.assets.illustration
        assert draft.article == base.article
        assert draft.research.claims == base.research.claims
        assert draft.origin.changed_elements == {ElementKind.BACKGROUND}

    async def test_挿絵だけを新しい素材にする(self) -> None:
        illustrator = RecordingIllustrator()
        harness = Harness(illustrator=illustrator)
        work = await _work(harness)
        base = work.version(1)
        illustrator.calls.clear()

        draft = await harness.workflow.run(_regeneration(harness, work, ElementKind.ILLUSTRATION))

        assert [kind for kind, _ in illustrator.calls] == [AssetKind.ILLUSTRATION]
        assert draft.assets.illustration is not None
        assert base.assets.illustration is not None
        assert draft.assets.illustration.asset_id != base.assets.illustration.asset_id
        assert draft.assets.background == base.assets.background

    async def test_追加指示がなければ指摘なしで描く(self) -> None:
        illustrator = RecordingIllustrator()
        harness = Harness(illustrator=illustrator)
        work = await _work(harness)
        illustrator.calls.clear()

        await harness.workflow.run(_regeneration(harness, work, ElementKind.BACKGROUND, None))

        assert illustrator.calls == [(AssetKind.BACKGROUND, ())]

    async def test_画像の工程を記録する(self) -> None:
        harness = Harness()
        work = await _work(harness)
        job = _regeneration(harness, work, ElementKind.ILLUSTRATION)

        await harness.workflow.run(job)

        assert harness.saved(job).completed_steps == (JobStep.ILLUSTRATING,)


class Test組版で収まらない:
    async def test_本文を短くして組版し直し変えた要素に含める(self) -> None:
        from tests.fakes.fake_typesetter import FakeTypesetter

        reporter = RecordingReporter()
        typesetter = FakeTypesetter(
            *PAGE_SIZE, overflows=[frozenset(), frozenset({ElementKind.BODY})]
        )
        harness = Harness(typesetter=typesetter, reporter=reporter)
        work = await _work(harness)  # 1回目の組版は収まる
        job = _regeneration(harness, work, ElementKind.TITLE)

        draft = await harness.workflow.run(job)

        assert [r.shorten for r in reporter.requests] == [False, True]
        assert draft.origin.changed_elements == {ElementKind.TITLE, ElementKind.BODY}
        assert harness.saved(job).revision_count == 1

    async def test_上限を超えて収まらなければ失敗する(self) -> None:
        from tests.fakes.fake_typesetter import FakeTypesetter

        body = frozenset({ElementKind.BODY})
        typesetter = FakeTypesetter(*PAGE_SIZE, overflows=[frozenset(), body, body])
        harness = Harness(typesetter=typesetter, max_revisions=1)
        work = await _work(harness)
        job = _regeneration(harness, work, ElementKind.TITLE)

        with pytest.raises(GenerationFailedError) as raised:
            await harness.workflow.run(job)

        assert raised.value.reason.step is JobStep.TYPESETTING


class Test対象が見つからない:
    async def test_作品がなければ作品が見つからない(self) -> None:
        harness = Harness()
        work = await _work(harness)
        job = _regeneration(harness, work, ElementKind.BODY)
        harness.works.delete(work.id)

        with pytest.raises(WorkNotFoundError):
            await harness.workflow.run(job)
