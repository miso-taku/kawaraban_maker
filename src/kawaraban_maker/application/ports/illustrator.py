"""絵師エージェントのポート."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from kawaraban_maker.application.ports.agent_result import AgentResult
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.image_asset import AssetKind


@dataclass(frozen=True)
class GeneratedImage:
    """生成した画像（PNG）と、生成に使った画像生成指示."""

    png: bytes
    prompt: str

    def __post_init__(self) -> None:
        if not self.png:
            raise ValueError("画像が空です")
        if not self.prompt.strip():
            raise ValueError("画像生成指示は必須です")


class Illustrator(ABC):
    """文字を描かない背景・挿絵を生成する（FR-209）."""

    @abstractmethod
    async def illustrate(
        self,
        plan: EditorialPlan,
        medium: Medium,
        kind: AssetKind,
        feedback: tuple[str, ...] = (),
    ) -> AgentResult[GeneratedImage]:
        """背景（BACKGROUND）または挿絵（ILLUSTRATION）を生成する.

        Args:
            feedback: 考証の指摘など、描き直しで反映させる内容.

        Raises:
            ValueError: 背景・挿絵以外の種類、または挿絵のない媒体の挿絵を求めた場合.
            AIServiceError: AIサービスの異常.
        """
