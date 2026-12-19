"""失敗理由のテスト."""

import pytest

from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from tests.fakes.builders import a_failure_reason


def test_失敗した工程_利用者向けメッセージ_再試行の可否を保持する() -> None:
    reason = FailureReason(JobStep.REVIEWING, "考証に合格しませんでした", retryable=False)

    assert reason.step is JobStep.REVIEWING
    assert reason.message == "考証に合格しませんでした"
    assert reason.retryable is False


def test_工程に入る前の失敗は工程なしで表せる() -> None:
    assert FailureReason(None, "起動前に中断しました", retryable=True).step is None


@pytest.mark.parametrize("message", ["", "  \n"])
def test_メッセージが空の場合ValueErrorになる(message: str) -> None:
    with pytest.raises(ValueError, match="メッセージ"):
        FailureReason(JobStep.RESEARCHING, message, retryable=True)


def test_同じ内容の失敗理由は等しい() -> None:
    assert a_failure_reason() == a_failure_reason()
