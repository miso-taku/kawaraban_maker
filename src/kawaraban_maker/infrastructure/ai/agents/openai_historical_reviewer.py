"""歴史考証エージェント（OpenAI）. 記事・記述の分類・挿絵を、歴史調査と照らして評価する."""

from pydantic_ai.messages import BinaryContent, UserContent
from pydantic_ai.models import Model

from kawaraban_maker.application.ports.agent_result import AgentResult, AIServiceError
from kawaraban_maker.application.ports.clock import Clock
from kawaraban_maker.application.ports.historical_reviewer import HistoricalReviewer
from kawaraban_maker.application.ports.reporter import WrittenArticle
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.model_price import PriceTable
from kawaraban_maker.domain.models.shared.medium import MediumSpec
from kawaraban_maker.domain.models.shared.review_result import ReviewResult
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.infrastructure.ai.agents.structured_agent import StructuredAgent
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.mappers.review_mapper import map_review_result
from kawaraban_maker.infrastructure.ai.prompts.article_prompt import render_article
from kawaraban_maker.infrastructure.ai.prompts.loader import load_prompt
from kawaraban_maker.infrastructure.ai.prompts.medium_prompt import render_medium
from kawaraban_maker.infrastructure.ai.prompts.research_prompt import render_research
from kawaraban_maker.infrastructure.ai.retry import FORMAT_ERROR_MESSAGE
from kawaraban_maker.infrastructure.ai.schemas.historical_reviewer_output import (
    HistoricalReviewerOutput,
)
from kawaraban_maker.infrastructure.ai.usage import usage_record_from

ROLE = "historical_reviewer"


class OpenAIHistoricalReviewer(HistoricalReviewer):
    """記事・挿絵を歴史調査と照らして評価する. 合否の判定はドメインが行う（FR-110）."""

    def __init__(
        self,
        model: Model,
        model_name: str,
        prices: PriceTable,
        clock: Clock,
        timeout_seconds: float,
        prompt_version: str = "v1",
    ) -> None:
        self._model_name = model_name
        self._prices = prices
        self._clock = clock
        self._agent = StructuredAgent(
            model,
            HistoricalReviewerOutput,
            load_prompt(ROLE, prompt_version, "review"),
            timeout_seconds,
        )

    async def review(
        self,
        research: HistoricalResearch,
        written: WrittenArticle,
        illustration_png: bytes | None,
    ) -> AgentResult[ReviewResult]:
        """考証結果を返す. 報道時点の検証のため、後世の情報も歴史調査として渡す.

        Raises:
            AIServiceError: AIサービスの異常、または出力が考証結果として成り立たない場合。
        """
        medium = written.article.medium
        text = (
            f"{render_medium(medium)}\n{render_research(research, include_later=True)}\n"
            f"{render_article(written, research)}\n"
            "上の記事を考証してください。"
        )
        prompt: list[UserContent] = [text]
        has_illustration = illustration_png is not None and MediumSpec.of(medium).has_illustration
        if illustration_png is not None and has_illustration:
            prompt.append(BinaryContent(data=illustration_png, media_type="image/png"))
        output, usage = await self._agent.run(prompt)
        try:
            result = map_review_result(output, medium, has_illustration, self._clock.now())
        except MalformedOutputError as error:
            raise AIServiceError(FORMAT_ERROR_MESSAGE, retryable=True) from error
        record = usage_record_from(usage, JobStep.REVIEWING, self._model_name, self._prices)
        return AgentResult(result, [record])
