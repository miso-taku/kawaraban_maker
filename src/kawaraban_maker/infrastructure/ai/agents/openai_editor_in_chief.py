"""編集長エージェント（OpenAI）. 歴史調査から媒体に合った編集方針を決める."""

from html import escape

from pydantic_ai.models import Model

from kawaraban_maker.application.ports.agent_result import AgentResult, AIServiceError
from kawaraban_maker.application.ports.editor_in_chief import EditorInChief
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.model_price import PriceTable
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.infrastructure.ai.agents.structured_agent import StructuredAgent
from kawaraban_maker.infrastructure.ai.mappers.editorial_plan_mapper import map_editorial_plan
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.prompts.loader import load_prompt
from kawaraban_maker.infrastructure.ai.prompts.medium_prompt import render_medium
from kawaraban_maker.infrastructure.ai.prompts.research_prompt import render_research
from kawaraban_maker.infrastructure.ai.retry import FORMAT_ERROR_MESSAGE
from kawaraban_maker.infrastructure.ai.schemas.editor_in_chief_output import EditorInChiefOutput
from kawaraban_maker.infrastructure.ai.usage import usage_record_from

ROLE = "editor_in_chief"


class OpenAIEditorInChief(EditorInChief):
    """歴史調査から、媒体に合った編集方針を決める."""

    def __init__(
        self,
        model: Model,
        model_name: str,
        prices: PriceTable,
        timeout_seconds: float,
        prompt_version: str = "v1",
    ) -> None:
        self._model_name = model_name
        self._prices = prices
        self._agent = StructuredAgent(
            model, EditorInChiefOutput, load_prompt(ROLE, prompt_version, "plan"), timeout_seconds
        )

    async def plan(
        self, research: HistoricalResearch, medium: Medium, publisher: Publisher
    ) -> AgentResult[EditorialPlan]:
        """編集方針を返す.

        Raises:
            AIServiceError: AIサービスの異常、または出力が方針として成り立たない場合。
        """
        prompt = (
            f"{render_medium(medium)}\n"
            f"<publisher>{escape(publisher.name, quote=False)}</publisher>\n"
            f"{render_research(research, include_later=False)}\n"
            "上の歴史調査をもとに、編集方針を決めてください。"
        )
        output, usage = await self._agent.run(prompt)
        try:
            plan = map_editorial_plan(output, medium)
        except MalformedOutputError as error:
            raise AIServiceError(FORMAT_ERROR_MESSAGE, retryable=True) from error
        record = usage_record_from(usage, JobStep.PLANNING, self._model_name, self._prices)
        return AgentResult(plan, [record])
