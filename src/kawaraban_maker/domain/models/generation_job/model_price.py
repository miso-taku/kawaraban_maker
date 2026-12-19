"""モデルの単価と単価表（概算費用の計算）."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from types import MappingProxyType

from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord

_TOKENS_PER_UNIT = 1_000_000


@dataclass(frozen=True)
class ModelPrice:
    """モデルの単価（USD）. トークンは100万トークンあたり、画像は1枚あたり."""

    input_per_million: float
    output_per_million: float
    per_image: float = 0.0

    def __post_init__(self) -> None:
        if min(self.input_per_million, self.output_per_million, self.per_image) < 0:
            raise ValueError("単価は0以上で指定してください")

    def cost_of(self, input_tokens: int, output_tokens: int, image_count: int) -> float:
        """利用量に対する概算費用（USD）."""
        return (
            input_tokens * self.input_per_million / _TOKENS_PER_UNIT
            + output_tokens * self.output_per_million / _TOKENS_PER_UNIT
            + image_count * self.per_image
        )


@dataclass(frozen=True)
class PriceTable:
    """単価表. モデル名から単価を引き、利用量に概算費用を付ける（NFR-18）."""

    prices: Mapping[str, ModelPrice]

    def __post_init__(self) -> None:
        object.__setattr__(self, "prices", MappingProxyType(dict(self.prices)))

    def has_price(self, model_name: str) -> bool:
        return model_name in self.prices

    def priced(self, usage: UsageRecord) -> UsageRecord:
        """単価があれば概算費用を付けた利用量を返す. 費用が既にある・単価がなければそのまま返す."""
        price = self.prices.get(usage.model_name)
        if price is None or usage.estimated_cost_usd is not None:
            return usage
        cost = price.cost_of(usage.input_tokens, usage.output_tokens, usage.image_count)
        return replace(usage, estimated_cost_usd=cost)
