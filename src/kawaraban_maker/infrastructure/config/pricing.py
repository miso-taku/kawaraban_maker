"""単価表（config/pricing.toml）の読み込み."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kawaraban_maker.domain.models.generation_job.model_price import ModelPrice, PriceTable

DEFAULT_PRICING_PATH = Path("config/pricing.toml")


class _PriceEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    input_per_million: float = Field(ge=0)
    output_per_million: float = Field(ge=0)
    per_image: float = Field(default=0.0, ge=0)


def load_price_table(path: Path | None = DEFAULT_PRICING_PATH) -> PriceTable:
    """単価表を読み込む. ファイルがなければ空の単価表（概算費用は出ない）.

    Raises:
        ValueError: 単価の値が不正・不足している場合（モデル名を含める）。
        tomllib.TOMLDecodeError: TOMLとして読めない場合。
    """
    if path is None or not path.exists():
        return PriceTable({})
    models = tomllib.loads(path.read_text(encoding="utf-8")).get("models", {})
    prices: dict[str, ModelPrice] = {}
    for model_name, raw in models.items():
        try:
            entry = _PriceEntry.model_validate(raw)
        except ValidationError as error:
            raise ValueError(f"単価表のモデル「{model_name}」の単価が不正です: {error}") from error
        prices[model_name] = ModelPrice(
            entry.input_per_million, entry.output_per_million, entry.per_image
        )
    return PriceTable(prices)
