"""単価（ModelPrice）・単価表（PriceTable）のテスト."""

from dataclasses import FrozenInstanceError

import pytest

from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.model_price import ModelPrice, PriceTable
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord


class TestModelPrice:
    def test_トークン数と画像枚数から概算費用を求める(self) -> None:
        price = ModelPrice(input_per_million=2.0, output_per_million=8.0, per_image=0.04)

        cost = price.cost_of(input_tokens=500_000, output_tokens=250_000, image_count=3)

        assert cost == pytest.approx(1.0 + 2.0 + 0.12)

    def test_使っていない場合の費用は0(self) -> None:
        assert ModelPrice(1.0, 4.0).cost_of(0, 0, 0) == 0.0

    def test_画像単価の既定値は0(self) -> None:
        assert ModelPrice(1.0, 4.0).cost_of(0, 0, 5) == 0.0

    @pytest.mark.parametrize(
        ("input_per_million", "output_per_million", "per_image"),
        [(-0.01, 1.0, 0.0), (1.0, -0.01, 0.0), (1.0, 1.0, -0.01)],
    )
    def test_負の単価は拒否する(
        self, input_per_million: float, output_per_million: float, per_image: float
    ) -> None:
        with pytest.raises(ValueError, match="0以上"):
            ModelPrice(input_per_million, output_per_million, per_image)

    def test_単価は変更できない(self) -> None:
        price = ModelPrice(1.0, 4.0)

        with pytest.raises(FrozenInstanceError):
            price.per_image = 1.0  # type: ignore[misc]


def _usage(model: str = "gpt-a", cost: float | None = None) -> UsageRecord:
    return UsageRecord(JobStep.RESEARCHING, model, 1_000_000, 500_000, 0, cost)


class TestPriceTable:
    def test_単価のあるモデルの利用量に概算費用を付ける(self) -> None:
        table = PriceTable({"gpt-a": ModelPrice(1.0, 4.0)})

        priced = table.priced(_usage())

        assert priced.estimated_cost_usd == pytest.approx(3.0)
        assert priced.input_tokens == 1_000_000
        assert priced.step is JobStep.RESEARCHING

    def test_単価のないモデルの費用はNoneのまま(self) -> None:
        table = PriceTable({"gpt-a": ModelPrice(1.0, 4.0)})

        assert table.priced(_usage("gpt-unknown")).estimated_cost_usd is None

    def test_空の単価表はすべて費用なし(self) -> None:
        assert PriceTable({}).priced(_usage()).estimated_cost_usd is None

    def test_すでにある費用は上書きしない(self) -> None:
        table = PriceTable({"gpt-a": ModelPrice(1.0, 4.0)})

        assert table.priced(_usage(cost=9.0)).estimated_cost_usd == 9.0

    def test_単価の有無を調べられる(self) -> None:
        table = PriceTable({"gpt-a": ModelPrice(1.0, 4.0)})

        assert table.has_price("gpt-a")
        assert not table.has_price("gpt-b")

    def test_作成後に元の辞書を変えても単価表は変わらない(self) -> None:
        source = {"gpt-a": ModelPrice(1.0, 4.0)}
        table = PriceTable(source)

        source["gpt-b"] = ModelPrice(1.0, 4.0)

        assert not table.has_price("gpt-b")
