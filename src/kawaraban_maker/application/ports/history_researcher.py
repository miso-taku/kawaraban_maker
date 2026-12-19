"""歴史調査エージェントのポート."""

from abc import ABC, abstractmethod

from kawaraban_maker.application.ports.agent_result import AgentResult
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch


class HistoryResearcher(ABC):
    """出来事を調べ、報道時点・参考資料を含む歴史調査を作る（F-02）."""

    @abstractmethod
    async def research(
        self, event_query: EventQuery, medium: Medium
    ) -> AgentResult[HistoricalResearch]:
        """出来事を調べる. 記述の分類（claims）は空で返す（記事を書いた記者が分類する）.

        Raises:
            EventNotIdentifiedError: 出来事を資料で特定できない場合（FR-010）.
            InsufficientSourcesError: 出来事を裏付ける資料が足りない場合（TBD-05）.
            AIServiceError: AIサービスの異常.
        """
