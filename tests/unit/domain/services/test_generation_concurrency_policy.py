"""同時生成ポリシーのテスト."""

from collections.abc import Callable

import pytest

from kawaraban_maker.domain.exceptions import GenerationAlreadyRunningError
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.services.generation_concurrency_policy import (
    GenerationConcurrencyPolicy,
)
from tests.fakes.builders import FIXED_NOW, a_failure_reason, a_new_work_job, a_running_job


def test_同時に実行できる生成は1件である() -> None:
    assert GenerationConcurrencyPolicy.MAX_ACTIVE_JOBS == 1


def test_進行中のジョブがなければ生成を始められる() -> None:
    GenerationConcurrencyPolicy().ensure_can_start([])


@pytest.mark.parametrize("make_job", [a_new_work_job, lambda: a_running_job(JobStep.WRITING)])
def test_進行中のジョブがあれば生成を始められない(make_job: Callable[[], GenerationJob]) -> None:
    with pytest.raises(GenerationAlreadyRunningError, match="別の生成が実行中"):
        GenerationConcurrencyPolicy().ensure_can_start([make_job()])


def test_終了したジョブは数えない() -> None:
    finished = a_running_job()
    finished.fail(a_failure_reason(), FIXED_NOW)

    GenerationConcurrencyPolicy().ensure_can_start([finished])
