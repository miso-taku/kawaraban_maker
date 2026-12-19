"""利用量."""

from dataclasses import dataclass

from kawaraban_maker.domain.models.generation_job.job_status import JobStep


@dataclass(frozen=True)
class UsageRecord:
    """利用量（NFR-18）. AIの呼び出し1回ぶんのトークン数・画像枚数・概算費用."""

    step: JobStep
    model_name: str
    input_tokens: int = 0
    output_tokens: int = 0
    image_count: int = 0
    estimated_cost_usd: float | None = None  # 単価表がないモデルは None

    def __post_init__(self) -> None:
        if not self.model_name.strip():
            raise ValueError("モデル名は必須です")
        if min(self.input_tokens, self.output_tokens, self.image_count) < 0:
            raise ValueError("トークン数・画像枚数は0以上で指定してください")
        if self.estimated_cost_usd is not None and self.estimated_cost_usd < 0:
            raise ValueError("概算費用は0以上で指定してください")
