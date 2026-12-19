"""未設定のAIエージェント. フェイクAIでない起動で使う仮の実装（R-11〜R-14 で本物に置き換える）."""

from typing import NoReturn

from kawaraban_maker.application.ports.agent_result import AgentResult, AIServiceError
from kawaraban_maker.application.ports.editor_in_chief import EditorInChief
from kawaraban_maker.application.ports.historical_reviewer import HistoricalReviewer
from kawaraban_maker.application.ports.history_researcher import HistoryResearcher
from kawaraban_maker.application.ports.illustrator import GeneratedImage, Illustrator
from kawaraban_maker.application.ports.reporter import Reporter, RevisionRequest, WrittenArticle
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.shared.review_result import ReviewResult
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.domain.models.work.image_asset import AssetKind

UNCONFIGURED_MESSAGE = (
    "AIエージェントが設定されていません。フェイクAI（KAWARABAN_FAKE_AI=true）で起動してください"
)


def _unconfigured() -> NoReturn:
    raise AIServiceError(UNCONFIGURED_MESSAGE, retryable=False)


class UnconfiguredHistoryResearcher(HistoryResearcher):
    async def research(
        self, event_query: EventQuery, medium: Medium
    ) -> AgentResult[HistoricalResearch]:
        _unconfigured()


class UnconfiguredEditorInChief(EditorInChief):
    async def plan(
        self, research: HistoricalResearch, medium: Medium, publisher: Publisher
    ) -> AgentResult[EditorialPlan]:
        _unconfigured()


class UnconfiguredReporter(Reporter):
    async def write(
        self, research: HistoricalResearch, plan: EditorialPlan
    ) -> AgentResult[WrittenArticle]:
        _unconfigured()

    async def revise(
        self,
        research: HistoricalResearch,
        plan: EditorialPlan,
        current: WrittenArticle,
        request: RevisionRequest,
    ) -> AgentResult[WrittenArticle]:
        _unconfigured()


class UnconfiguredIllustrator(Illustrator):
    async def illustrate(
        self,
        plan: EditorialPlan,
        medium: Medium,
        kind: AssetKind,
        feedback: tuple[str, ...] = (),
    ) -> AgentResult[GeneratedImage]:
        _unconfigured()


class UnconfiguredHistoricalReviewer(HistoricalReviewer):
    async def review(
        self,
        research: HistoricalResearch,
        written: WrittenArticle,
        illustration_png: bytes | None,
    ) -> AgentResult[ReviewResult]:
        _unconfigured()
