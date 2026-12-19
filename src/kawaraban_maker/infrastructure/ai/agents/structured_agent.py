"""構造化出力エージェントの共通部品（編集長・記者・絵師・歴史考証が使う）."""

from collections.abc import Sequence

from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.messages import UserContent
from pydantic_ai.models import Model
from pydantic_ai.usage import RunUsage

from kawaraban_maker.domain.exceptions import DomainError
from kawaraban_maker.infrastructure.ai.retry import to_ai_service_error

OUTPUT_RETRIES = 1  # 構造化出力の検証に失敗したときの再要求は1回だけ


class StructuredAgent[T: BaseModel]:
    """PydanticAI の Agent を包み、出力と利用量を返し、例外を `AIServiceError` にする."""

    def __init__(
        self, model: Model, output_type: type[T], instructions: str, timeout_seconds: float
    ) -> None:
        self._agent: Agent[None, T] = Agent(
            model,
            output_type=output_type,
            instructions=instructions,
            retries={"output": OUTPUT_RETRIES},
            model_settings={"timeout": timeout_seconds},
        )

    async def run(self, prompt: str | Sequence[UserContent]) -> tuple[T, RunUsage]:
        """依頼を実行する.

        Raises:
            AIServiceError: AIサービスの異常（再試行の可否つき）。
            DomainError: そのまま通す。
        """
        try:
            result = await self._agent.run(prompt)
        except DomainError:
            raise
        except Exception as error:
            raise to_ai_service_error(error) from error
        return result.output, result.usage
