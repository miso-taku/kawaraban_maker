"""テスト用のWeb検索（外部APIを呼ばず、決めた結果か例外を返す）."""

from pydantic_ai.usage import RunUsage

from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.infrastructure.ai.web_search import SearchFindings, SearchHit, WebSearcher

HIT_PERRY = SearchHit("https://example.com/perry", "ペリー来航", "米国艦隊が浦賀沖に来航した")
HIT_KUROFUNE = SearchHit("https://www.example.org/kurofune", "黒船とは", "四隻の艦隊であった")


class FakeWebSearcher(WebSearcher):
    def __init__(
        self,
        hits: tuple[SearchHit, ...] = (HIT_PERRY, HIT_KUROFUNE),
        memo: str = "嘉永六年六月、米国の艦隊が浦賀沖に来航した。",
        error: Exception | None = None,
    ) -> None:
        self._findings = SearchFindings(memo, hits, RunUsage(input_tokens=1000, output_tokens=200))
        self._error = error
        self.calls: list[tuple[EventQuery, Medium]] = []

    async def search(self, event_query: EventQuery, medium: Medium) -> SearchFindings:
        self.calls.append((event_query, medium))
        if self._error is not None:
            raise self._error
        return self._findings
