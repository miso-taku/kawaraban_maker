"""利用量のテスト."""

import pytest

from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from tests.fakes.builders import a_usage


def test_既定ではトークン数と画像枚数が0で概算費用は不明になる() -> None:
    usage = UsageRecord(JobStep.WRITING, "model-a")

    assert (usage.input_tokens, usage.output_tokens, usage.image_count) == (0, 0, 0)
    assert usage.estimated_cost_usd is None


def test_利用量を保持する() -> None:
    usage = UsageRecord(JobStep.ILLUSTRATING, "image-model", 10, 20, 1, 0.04)

    assert usage.image_count == 1
    assert usage.estimated_cost_usd == 0.04


@pytest.mark.parametrize("model_name", ["", " "])
def test_モデル名が空の場合ValueErrorになる(model_name: str) -> None:
    with pytest.raises(ValueError, match="モデル名"):
        UsageRecord(JobStep.WRITING, model_name)


@pytest.mark.parametrize(
    "field", ["input_tokens", "output_tokens", "image_count", "estimated_cost_usd"]
)
def test_数量や費用が負の場合ValueErrorになる(field: str) -> None:
    with pytest.raises(ValueError, match="0以上"):
        UsageRecord(JobStep.WRITING, "model-a", **{field: -1})


def test_費用0を受け付ける() -> None:
    assert UsageRecord(JobStep.WRITING, "model-a", estimated_cost_usd=0.0).estimated_cost_usd == 0


def test_同じ内容の利用量は等しい() -> None:
    assert a_usage() == a_usage()
