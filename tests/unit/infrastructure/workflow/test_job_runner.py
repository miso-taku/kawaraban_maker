"""生成ジョブのバックグラウンド実行（JobRunner）のテスト."""

import asyncio
import logging
from uuid import UUID, uuid4

import pytest

from kawaraban_maker.application.ports.job_launcher import LauncherClosedError
from kawaraban_maker.infrastructure.workflow.job_runner import JobRunner


async def test_起動したジョブを実行する() -> None:
    done: list[UUID] = []

    async def run(job_id: UUID) -> None:
        done.append(job_id)

    runner = JobRunner(run)
    job_id = uuid4()

    runner.launch(job_id)
    await runner.wait_idle()

    assert done == [job_id]


async def test_終わったタスクは保持しない() -> None:
    async def run(job_id: UUID) -> None:
        return None

    runner = JobRunner(run)
    runner.launch(uuid4())
    assert runner.running_count == 1

    await runner.wait_idle()

    assert runner.running_count == 0


async def test_想定外の例外はログに出す(caplog: pytest.LogCaptureFixture) -> None:
    async def run(job_id: UUID) -> None:
        raise RuntimeError("boom")

    runner = JobRunner(run)
    job_id = uuid4()

    with caplog.at_level(logging.ERROR):
        runner.launch(job_id)
        await runner.wait_idle()

    assert str(job_id) in caplog.text


async def test_終了時に残ったタスクを取り消す() -> None:
    cancelled = asyncio.Event()
    started = asyncio.Event()

    async def run(job_id: UUID) -> None:
        started.set()
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled.set()
            raise

    runner = JobRunner(run)
    runner.launch(uuid4())
    await started.wait()

    await runner.shutdown()

    assert cancelled.is_set()
    assert runner.running_count == 0


async def test_終了後は起動できない() -> None:
    async def run(job_id: UUID) -> None:
        return None

    runner = JobRunner(run)
    await runner.shutdown()

    with pytest.raises(LauncherClosedError):
        runner.launch(uuid4())
