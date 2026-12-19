"""生成ジョブのバックグラウンド実行（同一プロセスの asyncio タスク）."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from uuid import UUID

from kawaraban_maker.application.ports.job_launcher import JobLauncher, LauncherClosedError

logger = logging.getLogger(__name__)


class JobRunner(JobLauncher):
    """ジョブの実行関数を asyncio タスクとして動かし、終了時に取り消す.

    実行関数（RunGenerationJob.execute）は Composition Root から注入する
    （infrastructure は usecases を import しない）。取り消されたジョブは実行中のまま残り、
    次回起動時の中断ジョブ整理で失敗になる。
    """

    def __init__(self, run: Callable[[UUID], Awaitable[None]]) -> None:
        self._run = run
        self._tasks: set[asyncio.Task[None]] = set()
        self._closed = False

    @property
    def running_count(self) -> int:
        return len(self._tasks)

    def launch(self, job_id: UUID) -> None:
        if self._closed:
            raise LauncherClosedError("終了処理中のため生成を開始できません")
        task = asyncio.get_running_loop().create_task(
            self._guarded(job_id), name=f"generation-job-{job_id}"
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _guarded(self, job_id: UUID) -> None:
        try:
            await self._run(job_id)
        except Exception:
            logger.exception("生成ジョブ %s の実行で想定外のエラー", job_id)

    async def wait_idle(self) -> None:
        """実行中のタスクがすべて終わるまで待つ."""
        while self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

    async def shutdown(self) -> None:
        """新しい起動を止め、残ったタスクを取り消して終わるのを待つ."""
        self._closed = True
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
