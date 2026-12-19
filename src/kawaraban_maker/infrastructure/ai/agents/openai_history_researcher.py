"""歴史調査エージェント（OpenAI）.

検索（Web検索ツール）と整理（構造化出力）の2段階で調べる。参考資料は検索で実際に取得した
資料だけで、整理段階のAIは資料を番号で選ぶだけにする（FR-107）。
"""

from html import escape

from pydantic_ai import Agent
from pydantic_ai.models import Model
from pydantic_ai.usage import RunUsage

from kawaraban_maker.application.ports.agent_result import AgentResult, AIServiceError
from kawaraban_maker.application.ports.clock import Clock
from kawaraban_maker.application.ports.history_researcher import HistoryResearcher
from kawaraban_maker.domain.exceptions import DomainError
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.model_price import PriceTable
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.infrastructure.ai.mappers.history_research_mapper import (
    MalformedResearchOutputError,
    map_research_output,
    source_label,
)
from kawaraban_maker.infrastructure.ai.prompts.loader import load_prompt
from kawaraban_maker.infrastructure.ai.retry import FORMAT_ERROR_MESSAGE, to_ai_service_error
from kawaraban_maker.infrastructure.ai.schemas.history_researcher_output import (
    HistoryResearcherOutput,
)
from kawaraban_maker.infrastructure.ai.usage import usage_record_from
from kawaraban_maker.infrastructure.ai.web_search import SearchFindings, SearchHit, WebSearcher

ROLE = "history_researcher"
OUTPUT_RETRIES = 1  # 構造化出力の検証に失敗したときの再要求は1回だけ


def _source_block(index: int, hit: SearchHit) -> str:
    return (
        f'<source id="{source_label(index)}" title="{escape(hit.title)}" '
        f'url="{escape(hit.url)}">{escape(hit.excerpt, quote=False)}</source>'
    )


def _organize_prompt(event_query: EventQuery, medium: Medium, findings: SearchFindings) -> str:
    """資料は区切りタグで囲み、中身をエスケープして区切りを壊せないようにする（NFR-23）."""
    sources = "\n".join(_source_block(i, hit) for i, hit in enumerate(findings.hits))
    return (
        f"<event>{escape(event_query.text, quote=False)}</event>\n"
        f"<medium>{medium.value}</medium>\n"
        f"<search_memo>\n{escape(findings.memo, quote=False)}\n</search_memo>\n"
        f"{sources}\n"
        "上の資料だけを根拠に、調査結果をまとめてください。"
    )


class OpenAIHistoryResearcher(HistoryResearcher):
    """出来事を調べ、報道時点・参考資料を含む歴史調査を作る（F-02）."""

    def __init__(
        self,
        searcher: WebSearcher,
        model: Model,
        model_name: str,
        prices: PriceTable,
        clock: Clock,
        timeout_seconds: float,
        prompt_version: str = "v1",
    ) -> None:
        self._searcher = searcher
        self._model_name = model_name
        self._prices = prices
        self._clock = clock
        self._agent = Agent(
            model,
            output_type=HistoryResearcherOutput,
            instructions=load_prompt(ROLE, prompt_version, "organize"),
            retries={"output": OUTPUT_RETRIES},
            model_settings={"timeout": timeout_seconds},
        )

    async def research(
        self, event_query: EventQuery, medium: Medium
    ) -> AgentResult[HistoricalResearch]:
        """出来事を調べる. 記述の分類（claims）は空で返す.

        Raises:
            EventNotIdentifiedError: 出来事を資料で特定できない場合（FR-010）。
            InsufficientSourcesError: 出来事を裏付ける資料が足りない場合（TBD-05）。
            AIServiceError: AIサービスの異常。
        """
        try:
            findings = await self._searcher.search(event_query, medium)
            organized = await self._agent.run(_organize_prompt(event_query, medium, findings))
        except DomainError:
            raise
        except Exception as error:
            raise to_ai_service_error(error) from error
        try:
            research = map_research_output(organized.output, findings.hits, self._clock.now())
        except MalformedResearchOutputError as error:
            raise AIServiceError(FORMAT_ERROR_MESSAGE, retryable=True) from error
        usages = [self._usage(findings.usage), self._usage(organized.usage)]
        return AgentResult(research, usages)

    def _usage(self, usage: RunUsage) -> UsageRecord:
        return usage_record_from(usage, JobStep.RESEARCHING, self._model_name, self._prices)
