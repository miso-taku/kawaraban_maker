"""編集長エージェントのポート."""

from abc import ABC, abstractmethod

from kawaraban_maker.application.ports.agent_result import AgentResult
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch


class EditorInChief(ABC):
    """歴史調査から、媒体に合った編集方針を決める."""

    @abstractmethod
    async def plan(
        self, research: HistoricalResearch, medium: Medium, publisher: Publisher
    ) -> AgentResult[EditorialPlan]:
        """編集方針を返す.

        Raises:
            AIServiceError: AIサービスの異常.
        """
