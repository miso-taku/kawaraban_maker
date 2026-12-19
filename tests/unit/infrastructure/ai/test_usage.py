"""利用量 → UsageRecord の変換のテスト."""

import pytest
from pydantic_ai.usage import RunUsage

from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.model_price import ModelPrice, PriceTable
from kawaraban_maker.infrastructure.ai.usage import usage_record_from


def test_トークン数をUsageRecordにし単価表で概算費用を付ける() -> None:
    table = PriceTable({"gpt-a": ModelPrice(1.0, 4.0)})
    run = RunUsage(input_tokens=1_000_000, output_tokens=500_000)

    record = usage_record_from(run, JobStep.RESEARCHING, "gpt-a", table)

    assert (record.step, record.model_name) == (JobStep.RESEARCHING, "gpt-a")
    assert (record.input_tokens, record.output_tokens, record.image_count) == (
        1_000_000,
        500_000,
        0,
    )
    assert record.estimated_cost_usd == pytest.approx(3.0)


def test_単価のないモデルは概算費用がNone() -> None:
    record = usage_record_from(
        RunUsage(input_tokens=10, output_tokens=5), JobStep.RESEARCHING, "gpt-x", PriceTable({})
    )

    assert record.estimated_cost_usd is None
    assert record.input_tokens == 10


def test_使われていない場合は0トークンになる() -> None:
    record = usage_record_from(RunUsage(), JobStep.RESEARCHING, "gpt-x", PriceTable({}))

    assert (record.input_tokens, record.output_tokens) == (0, 0)
