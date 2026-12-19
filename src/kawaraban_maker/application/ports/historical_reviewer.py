"""歴史考証エージェントのポート."""

from abc import ABC, abstractmethod

from kawaraban_maker.application.ports.agent_result import AgentResult
from kawaraban_maker.application.ports.reporter import WrittenArticle
from kawaraban_maker.domain.models.shared.review_result import ReviewResult
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch


class HistoricalReviewer(ABC):
    """記事・記述の分類・挿絵を、歴史調査と照らして評価する（PRD 10.2節）."""

    @abstractmethod
    async def review(
        self,
        research: HistoricalResearch,
        written: WrittenArticle,
        illustration_png: bytes | None,
    ) -> AgentResult[ReviewResult]:
        """考証結果を返す. 合否の判定はドメイン（ReviewResult.verdict）が行う.

        Raises:
            AIServiceError: AIサービスの異常.
        """
