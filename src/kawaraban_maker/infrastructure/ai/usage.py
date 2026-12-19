"""PydanticAI の利用量 → UsageRecord（単価表から概算費用）."""

from pydantic_ai.usage import RunUsage

from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.model_price import PriceTable
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord


def usage_record_from(
    usage: RunUsage, step: JobStep, model_name: str, prices: PriceTable
) -> UsageRecord:
    """エージェント1回の実行の利用量を、概算費用つきの利用量にする（NFR-18）."""
    record = UsageRecord(
        step=step,
        model_name=model_name,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
    )
    return prices.priced(record)
