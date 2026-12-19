"""生成ワークフロー（Pydantic Graph）のテスト. フェイクAIと Fake の組版（ブラウザなし）で動かす."""

import asyncio

import pytest

from kawaraban_maker.application.ports.agent_result import AgentResult, AIServiceError
from kawaraban_maker.application.ports.generation_workflow import GenerationFailedError
from kawaraban_maker.application.ports.historical_reviewer import HistoricalReviewer
from kawaraban_maker.application.ports.illustrator import GeneratedImage
from kawaraban_maker.application.ports.reporter import WrittenArticle
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.review_result import (
    MANDATORY_ITEMS,
    Finding,
    QualityItem,
    ReviewResult,
)
from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.services.issue_date_notation import IssueDateNotation
from kawaraban_maker.infrastructure.ai.fake.fake_agents import (
    FakeEditorInChief,
    FakeHistoricalReviewer,
    FakeHistoryResearcher,
    FakeIllustrator,
    FakeReporter,
)
from kawaraban_maker.infrastructure.workflow.pydantic_graph_workflow import (
    PydanticGraphWorkflow,
    WorkflowDeps,
)
from tests.fakes.builders import FIXED_NOW, a_settings
from tests.fakes.fake_clock import FakeClock
from tests.fakes.fake_japanese_calendar import FakeJapaneseCalendar
from tests.fakes.fake_typesetter import FakeTypesetter
from tests.fakes.in_memory_asset_store import InMemoryAssetStore
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository

KUROFUNE_DATE = HistoricalDate(1853, DatePrecision.DAY, 7, 8)
KAEI = FakeJapaneseCalendar({KUROFUNE_DATE: [WarekiDate("嘉永", 6)]})
PAGE_SIZE = (30, 40)


def _review(findings: tuple[Finding, ...] = (), score: int = 85) -> ReviewResult:
    failed = {f.item for f in findings if f.item.is_mandatory}
    return ReviewResult(
        mandatory_passed={item: item not in failed for item in MANDATORY_ITEMS},
        scores={QualityItem.QA16_WRITING_STYLE: score},
        findings=findings,
        reviewed_at=FIXED_NOW,
    )


NEEDS_ILLUSTRATION_FIX = _review(
    (
        Finding(
            QualityItem.QA17_ILLUSTRATION_VALIDITY, ElementKind.ILLUSTRATION, "船を減らす", True
        ),
    ),
    score=30,
)
NEEDS_BODY_FIX = _review(
    (Finding(QualityItem.QA16_WRITING_STYLE, ElementKind.BODY, "文体が硬い", True),), score=30
)
UNFIXABLE = _review(
    (Finding(QualityItem.QA11_FACTUAL_CONSISTENCY, None, "出来事の取り違え", False),)
)


class ScriptedReviewer(HistoricalReviewer):
    """決めた順に考証結果を返す（尽きたら最後の結果を返し続ける）."""

    def __init__(self, *results: ReviewResult) -> None:
        self._results = list(results)
        self.illustrations: list[bytes | None] = []

    async def review(
        self, research: HistoricalResearch, written: WrittenArticle, illustration_png: bytes | None
    ) -> AgentResult[ReviewResult]:
        self.illustrations.append(illustration_png)
        result = self._results.pop(0) if len(self._results) > 1 else self._results[0]
        return AgentResult(result)


class Harness:
    def __init__(
        self,
        reviewer: HistoricalReviewer | None = None,
        typesetter: FakeTypesetter | None = None,
        calendar: FakeJapaneseCalendar = KAEI,
        max_revisions: int = 3,
        illustrator: FakeIllustrator | None = None,
        reporter: FakeReporter | None = None,
    ) -> None:
        self.jobs = InMemoryGenerationJobRepository()
        self.assets = InMemoryAssetStore()
        self.works = InMemoryWorkRepository()
        self.typesetter = typesetter or FakeTypesetter(*PAGE_SIZE)
        clock = FakeClock()
        self.deps = WorkflowDeps(
            history_researcher=FakeHistoryResearcher(clock),
            editor_in_chief=FakeEditorInChief(),
            reporter=reporter or FakeReporter(),
            illustrator=illustrator or FakeIllustrator(PAGE_SIZE),
            historical_reviewer=reviewer or FakeHistoricalReviewer(clock),
            typesetter=self.typesetter,
            assets=self.assets,
            jobs=self.jobs,
            works=self.works,
            issue_date_notation=IssueDateNotation(calendar),
            score_threshold=60,
            max_revisions=max_revisions,
        )
        self.workflow = PydanticGraphWorkflow(self.deps)

    def job(self, medium: Medium = Medium.KAWARABAN, event: str = "黒船来航") -> GenerationJob:
        job = GenerationJob.create_new_work(a_settings(medium, event_name=event), FIXED_NOW)
        job.start(FIXED_NOW)
        self.jobs.save(job)
        return job

    def saved(self, job: GenerationJob) -> GenerationJob:
        found = self.jobs.find_by_id(job.id)
        assert found is not None
        return found


class Test成功:
    async def test_瓦版の組版済みの下書きを返す(self) -> None:
        harness = Harness()
        job = harness.job()

        draft = await harness.workflow.run(job)

        assert draft.medium is Medium.KAWARABAN
        assert not draft.needs_rendering
        assert draft.origin.kind is VersionOriginKind.INITIAL
        assert draft.settings == job.settings
        assert draft.publisher == job.settings.publisher
        assert draft.review is not None
        assert draft.issue_date.display_text.startswith("嘉永六年")
        assert draft.research.claims
        assert {c.target for c in draft.research.claims} <= {
            ElementKind.TITLE,
            ElementKind.HEADLINE,
            ElementKind.BODY,
        }
        assets = draft.assets
        assert assets.background.origin is AssetOrigin.TEMPLATE_DEFAULT
        assert assets.illustration is not None
        assert assets.illustration.origin is AssetOrigin.AI_GENERATED
        assert assets.illustration.prompt is not None
        assert assets.composite.origin is AssetOrigin.RENDERED
        assert assets.thumbnail.kind is AssetKind.THUMBNAIL
        for asset in (assets.background, assets.illustration, assets.composite, assets.thumbnail):
            assert harness.assets.read(asset.asset_id)

    async def test_工程と利用量を記録して保存する(self) -> None:
        harness = Harness()
        job = harness.job()

        await harness.workflow.run(job)

        saved = harness.saved(job)
        assert saved.completed_steps == (
            JobStep.RESEARCHING,
            JobStep.PLANNING,
            JobStep.WRITING,
            JobStep.ILLUSTRATING,
            JobStep.REVIEWING,
        )
        assert saved.current_step is JobStep.TYPESETTING
        assert [u.step for u in saved.usages] == [
            JobStep.RESEARCHING,
            JobStep.PLANNING,
            JobStep.WRITING,
            JobStep.ILLUSTRATING,
            JobStep.REVIEWING,
        ]

    async def test_立て札は挿絵を描かない(self) -> None:
        harness = Harness()
        job = harness.job(Medium.TATEFUDA)

        draft = await harness.workflow.run(job)

        assert draft.assets.illustration is None
        assert JobStep.ILLUSTRATING not in harness.saved(job).completed_steps
        assert harness.typesetter.requests[0].illustration is None

    async def test_発行日の表記の理由を不確実性に追記する(self) -> None:
        harness = Harness(calendar=FakeJapaneseCalendar())
        job = harness.job()

        draft = await harness.workflow.run(job)

        assert draft.issue_date.display_text == "西暦一八五三年"
        assert draft.research.uncertainties


class Test考証後の自動修正:
    async def test_本文の指摘なら本文だけを書き直して再考証する(self) -> None:
        reviewer = ScriptedReviewer(NEEDS_BODY_FIX, _review())
        harness = Harness(reviewer=reviewer)
        job = harness.job()

        draft = await harness.workflow.run(job)

        saved = harness.saved(job)
        assert saved.revision_count == 1
        assert JobStep.REVISING in saved.completed_steps
        assert JobStep.REVISING in [u.step for u in saved.usages]
        assert draft.article.title == "黒船来航"
        assert len(reviewer.illustrations) == 2
        assert reviewer.illustrations[0] == reviewer.illustrations[1]

    async def test_挿絵の指摘なら指摘を伝えて挿絵だけを描き直す(self) -> None:
        reviewer = ScriptedReviewer(NEEDS_ILLUSTRATION_FIX, _review())
        harness = Harness(reviewer=reviewer)
        job = harness.job()

        draft = await harness.workflow.run(job)

        assert draft.assets.illustration is not None
        assert draft.assets.illustration.prompt is not None
        assert "船を減らす" in draft.assets.illustration.prompt
        assert reviewer.illustrations[0] != reviewer.illustrations[1]
        assert [u.step for u in harness.saved(job).usages].count(JobStep.REVISING) == 1

    async def test_上限に達したら主な指摘を添えて失敗する(self) -> None:
        harness = Harness(reviewer=ScriptedReviewer(NEEDS_BODY_FIX), max_revisions=1)
        job = harness.job()

        with pytest.raises(GenerationFailedError) as caught:
            await harness.workflow.run(job)

        reason = caught.value.reason
        assert reason.message.startswith("歴史考証の修正が上限に達しました")
        assert "文体が硬い" in reason.message
        assert reason.step is JobStep.REVIEWING
        assert reason.retryable
        assert harness.saved(job).revision_count == 1

    async def test_修正できない指摘なら失敗する(self) -> None:
        harness = Harness(reviewer=ScriptedReviewer(UNFIXABLE))
        job = harness.job()

        with pytest.raises(GenerationFailedError) as caught:
            await harness.workflow.run(job)

        assert caught.value.reason.message.startswith("歴史考証で修正できない問題が見つかりました")
        assert "出来事の取り違え" in caught.value.reason.message


class Test組版後の短縮:
    async def test_枠に収まらなければ本文を短くして組版し直す(self) -> None:
        typesetter = FakeTypesetter(*PAGE_SIZE, overflows=[frozenset({ElementKind.BODY})])
        harness = Harness(typesetter=typesetter)
        job = harness.job()

        draft = await harness.workflow.run(job)

        first, second = typesetter.requests
        assert len(second.article.body) < len(first.article.body)
        assert draft.article.body == second.article.body
        saved = harness.saved(job)
        assert saved.revision_count == 1
        assert saved.completed_steps.count(JobStep.TYPESETTING) == 1

    async def test_短縮の上限に達したら失敗する(self) -> None:
        overflows = [frozenset({ElementKind.BODY})] * 5
        harness = Harness(typesetter=FakeTypesetter(*PAGE_SIZE, overflows), max_revisions=2)
        job = harness.job()

        with pytest.raises(GenerationFailedError) as caught:
            await harness.workflow.run(job)

        assert caught.value.reason.message == "文章が枠に収まりませんでした"
        assert caught.value.reason.step is JobStep.TYPESETTING
        assert harness.saved(job).revision_count == 2

    async def test_文章以外が収まらなければ短縮せずに失敗する(self) -> None:
        overflows = [frozenset({ElementKind.PUBLISHER})]
        harness = Harness(typesetter=FakeTypesetter(*PAGE_SIZE, overflows))
        job = harness.job()

        with pytest.raises(GenerationFailedError) as caught:
            await harness.workflow.run(job)

        assert caught.value.reason.message == "文章が枠に収まりませんでした"
        assert harness.saved(job).revision_count == 0

    async def test_短縮後の再考証で上限に達したら収まらない旨で失敗する(self) -> None:
        reviewer = ScriptedReviewer(_review(), NEEDS_BODY_FIX)
        typesetter = FakeTypesetter(*PAGE_SIZE, overflows=[frozenset({ElementKind.BODY})])
        harness = Harness(reviewer=reviewer, typesetter=typesetter, max_revisions=1)
        job = harness.job()

        with pytest.raises(GenerationFailedError) as caught:
            await harness.workflow.run(job)

        assert caught.value.reason.message == "文章が枠に収まりませんでした"
        assert caught.value.reason.step is JobStep.REVIEWING


class FailingIllustrator(FakeIllustrator):
    def __init__(self, started: asyncio.Event) -> None:
        super().__init__(PAGE_SIZE)
        self._started = started

    async def illustrate(
        self,
        plan: EditorialPlan,
        medium: Medium,
        kind: AssetKind,
        feedback: tuple[str, ...] = (),
    ) -> AgentResult[GeneratedImage]:
        if kind is AssetKind.BACKGROUND:
            return await super().illustrate(plan, medium, kind, feedback)
        self._started.set()
        await asyncio.sleep(0)
        raise AIServiceError("画像を生成できませんでした", retryable=True)


class SlowReporter(FakeReporter):
    def __init__(self, started: asyncio.Event) -> None:
        self._started = started
        self.cancelled = False

    async def write(
        self, research: HistoricalResearch, plan: EditorialPlan
    ) -> AgentResult[WrittenArticle]:
        await asyncio.wait_for(self._started.wait(), timeout=1)  # 絵師と同時に動いている
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        return await super().write(research, plan)


class Test並列実行:
    async def test_挿絵の失敗で記事の執筆を取り消し元の例外を送出する(self) -> None:
        started = asyncio.Event()
        reporter = SlowReporter(started)
        harness = Harness(illustrator=FailingIllustrator(started), reporter=reporter)
        job = harness.job()

        with pytest.raises(AIServiceError, match="画像を生成できませんでした"):
            await asyncio.wait_for(harness.workflow.run(job), timeout=5)

        assert reporter.cancelled
