"""絵師エージェント（OpenAI）. 画像生成指示を書き、画像生成APIで挿絵・背景を描く."""

from typing import Protocol

from pydantic_ai.models import Model

from kawaraban_maker.application.ports.agent_result import AgentResult, AIServiceError
from kawaraban_maker.application.ports.illustrator import GeneratedImage, Illustrator
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.model_price import PriceTable
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from kawaraban_maker.domain.models.shared.medium import Medium, MediumSpec
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.infrastructure.ai.agents.structured_agent import StructuredAgent
from kawaraban_maker.infrastructure.ai.image_fit import fit_png, to_grayscale_png
from kawaraban_maker.infrastructure.ai.image_generation import GeneratedPng
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.mappers.image_prompt_mapper import map_image_prompt
from kawaraban_maker.infrastructure.ai.prompts.loader import load_prompt
from kawaraban_maker.infrastructure.ai.prompts.medium_prompt import render_medium
from kawaraban_maker.infrastructure.ai.prompts.plan_prompt import render_plan
from kawaraban_maker.infrastructure.ai.prompts.research_prompt import escape_text
from kawaraban_maker.infrastructure.ai.retry import FORMAT_ERROR_MESSAGE
from kawaraban_maker.infrastructure.ai.schemas.illustrator_output import IllustratorOutput
from kawaraban_maker.infrastructure.ai.usage import usage_record_from

ROLE = "illustrator"
ILLUSTRATION_SIZE = (1024, 1024)
BACKGROUND_REQUEST_SIZE = (1024, 1536)  # 画像生成APIの対応サイズのうち、紙面（縦長）に近いもの
_SECTIONS = {AssetKind.ILLUSTRATION: "illustration", AssetKind.BACKGROUND: "background"}


class ImageGenerating(Protocol):
    async def generate(self, prompt: str, size: tuple[int, int]) -> GeneratedPng: ...


class OpenAIIllustrator(Illustrator):
    """文字を描かない背景・挿絵を生成する（FR-209）."""

    def __init__(
        self,
        prompt_model: Model,
        prompt_model_name: str,
        generator: ImageGenerating,
        image_model_name: str,
        prices: PriceTable,
        page_size: tuple[int, int],
        timeout_seconds: float,
        prompt_version: str = "v1",
    ) -> None:
        self._prompt_model_name = prompt_model_name
        self._generator = generator
        self._image_model_name = image_model_name
        self._prices = prices
        self._page_size = page_size
        self._writers = {
            kind: StructuredAgent(
                prompt_model,
                IllustratorOutput,
                load_prompt(ROLE, prompt_version, section),
                timeout_seconds,
            )
            for kind, section in _SECTIONS.items()
        }

    async def illustrate(
        self,
        plan: EditorialPlan,
        medium: Medium,
        kind: AssetKind,
        feedback: tuple[str, ...] = (),
    ) -> AgentResult[GeneratedImage]:
        """背景（BACKGROUND）または挿絵（ILLUSTRATION）を生成する.

        Raises:
            ValueError: 背景・挿絵以外の種類、または挿絵のない媒体の挿絵を求めた場合。
            AIServiceError: AIサービスの異常、または画像が使えない場合。
        """
        if kind not in _SECTIONS:
            raise ValueError("描ける画像の種類は背景と挿絵だけです")
        if kind is AssetKind.ILLUSTRATION and not MediumSpec.of(medium).has_illustration:
            raise ValueError("挿絵のない媒体の挿絵は描けません")
        request_size, final_size = (
            (ILLUSTRATION_SIZE, ILLUSTRATION_SIZE)
            if kind is AssetKind.ILLUSTRATION
            else (BACKGROUND_REQUEST_SIZE, self._page_size)
        )
        output, text_usage = await self._writers[kind].run(
            self._prompt(plan, medium, kind, feedback)
        )
        try:
            prompt = map_image_prompt(output)
        except MalformedOutputError as error:
            raise AIServiceError(FORMAT_ERROR_MESSAGE, retryable=True) from error
        generated = await self._generator.generate(prompt, request_size)
        try:
            png = fit_png(generated.png, final_size)
            if kind is AssetKind.ILLUSTRATION:
                png = to_grayscale_png(png)  # 挿絵は白黒（墨の濃淡）に統一する
        except ValueError as error:
            raise AIServiceError(FORMAT_ERROR_MESSAGE, retryable=True) from error
        usages = [
            usage_record_from(
                text_usage, JobStep.ILLUSTRATING, self._prompt_model_name, self._prices
            ),
            self._prices.priced(
                UsageRecord(
                    JobStep.ILLUSTRATING,
                    self._image_model_name,
                    generated.input_tokens,
                    generated.output_tokens,
                    image_count=1,
                )
            ),
        ]
        return AgentResult(GeneratedImage(png, prompt), usages)

    @staticmethod
    def _prompt(
        plan: EditorialPlan, medium: Medium, kind: AssetKind, feedback: tuple[str, ...]
    ) -> str:
        # 構図方針は挿絵のためのもの。背景は主題を描かないので渡さない
        direction = kind is AssetKind.ILLUSTRATION
        parts = [render_medium(medium), render_plan(plan, include_direction=direction)]
        if feedback:
            items = "\n".join(f"- {escape_text(item)}" for item in feedback)
            parts.append(f"<feedback>\n{items}\n</feedback>")
        parts.append("上の方針をもとに、画像生成AIへの指示を書いてください。")
        return "\n".join(parts)
