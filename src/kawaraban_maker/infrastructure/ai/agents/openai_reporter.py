"""記者エージェント（OpenAI）. 媒体の文体で記事を書き、記述を史実・推察・創作に分類する."""

from pydantic_ai.models import Model

from kawaraban_maker.application.ports.agent_result import AgentResult, AIServiceError
from kawaraban_maker.application.ports.reporter import Reporter, RevisionRequest, WrittenArticle
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.model_price import PriceTable
from kawaraban_maker.domain.models.shared.medium import MediumSpec
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.infrastructure.ai.agents.structured_agent import StructuredAgent
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.mappers.reporter_mapper import (
    map_revised_article,
    map_written_article,
)
from kawaraban_maker.infrastructure.ai.prompts.article_prompt import render_article
from kawaraban_maker.infrastructure.ai.prompts.loader import load_prompt
from kawaraban_maker.infrastructure.ai.prompts.medium_prompt import render_medium
from kawaraban_maker.infrastructure.ai.prompts.plan_prompt import render_plan
from kawaraban_maker.infrastructure.ai.prompts.research_prompt import (
    escape_text,
    render_research,
)
from kawaraban_maker.infrastructure.ai.retry import FORMAT_ERROR_MESSAGE
from kawaraban_maker.infrastructure.ai.schemas.reporter_output import ReporterOutput
from kawaraban_maker.infrastructure.ai.usage import usage_record_from

ROLE = "reporter"


def _render_request(request: RevisionRequest, plan: EditorialPlan) -> str:
    targets = ",".join(sorted(element.value for element in request.targets))
    parts = [f"<revise_targets>{targets}</revise_targets>"]
    if request.findings:
        items = "\n".join(
            f"- [{f.target.value if f.target else '全体'}] {escape_text(f.description)}"
            for f in request.findings
        )
        parts.append(f"<findings>\n{items}\n</findings>")
    if request.instruction:
        text = escape_text(request.instruction)
        parts.append(f"<user_instruction>{text}</user_instruction>")
    if request.shorten:
        maximum = MediumSpec.of(plan.medium).body_length.maximum
        parts.append(f"<shorten>本文を{maximum}字以内に、今より短くする</shorten>")
    return "\n".join(parts)


def _context(research: HistoricalResearch, plan: EditorialPlan) -> str:
    """媒体・歴史調査（後世の情報は見せない: FR-103）・編集方針."""
    return (
        f"{render_medium(plan.medium)}\n"
        f"{render_research(research, include_later=False)}\n"
        f"{render_plan(plan)}"
    )


class OpenAIReporter(Reporter):
    """編集方針に沿って、媒体の文体で記事を書き、記述を分類する（F-03）."""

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
        self._writer = StructuredAgent(
            model, ReporterOutput, load_prompt(ROLE, prompt_version, "write"), timeout_seconds
        )
        self._reviser = StructuredAgent(
            model, ReporterOutput, load_prompt(ROLE, prompt_version, "revise"), timeout_seconds
        )

    async def write(
        self, research: HistoricalResearch, plan: EditorialPlan
    ) -> AgentResult[WrittenArticle]:
        """記事を書く.

        Raises:
            AIServiceError: AIサービスの異常、または出力が記事として成り立たない場合。
        """
        prompt = f"{_context(research, plan)}\n上の資料をもとに、記事を書いてください。"
        output, usage = await self._writer.run(prompt)
        try:
            written = map_written_article(output, research, plan.medium)
        except MalformedOutputError as error:
            raise AIServiceError(FORMAT_ERROR_MESSAGE, retryable=True) from error
        record = usage_record_from(usage, JobStep.WRITING, self._model_name, self._prices)
        return AgentResult(written, [record])

    async def revise(
        self,
        research: HistoricalResearch,
        plan: EditorialPlan,
        current: WrittenArticle,
        request: RevisionRequest,
    ) -> AgentResult[WrittenArticle]:
        """対象の文章だけを書き直した記事を返す. 対象外の文章と記述は変えない.

        Raises:
            AIServiceError: AIサービスの異常、または出力が記事として成り立たない場合。
        """
        spec = MediumSpec.of(plan.medium)
        if not any(spec.has(element) for element in request.targets):
            return AgentResult(current, [])  # 書き直せる対象がなければ、AIを呼ばず現在の記事を返す
        prompt = (
            f"{_context(research, plan)}\n"
            f"{render_article(current, research)}\n{_render_request(request, plan)}\n"
            "対象の文章を書き直してください。"
        )
        output, usage = await self._reviser.run(prompt)
        try:
            written = map_revised_article(output, research, current, request)
        except MalformedOutputError as error:
            raise AIServiceError(FORMAT_ERROR_MESSAGE, retryable=True) from error
        record = usage_record_from(usage, JobStep.REVISING, self._model_name, self._prices)
        return AgentResult(written, [record])
