"""生成ジョブの起動のポート."""

from abc import ABC, abstractmethod
from uuid import UUID


class LauncherClosedError(Exception):
    """終了処理中のため、ジョブを実行し始められない（503）."""


class JobLauncher(ABC):
    """受付済みのジョブをバックグラウンドで実行し始める（NFR-14）."""

    @abstractmethod
    def launch(self, job_id: UUID) -> None:
        """実行を始める. 完了を待たずに戻る.

        Raises:
            LauncherClosedError: 終了処理中で実行を始められない場合.
        """
