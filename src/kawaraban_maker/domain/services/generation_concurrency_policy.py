"""同時生成ポリシー."""

from collections.abc import Iterable

from kawaraban_maker.domain.exceptions import GenerationAlreadyRunningError
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob


class GenerationConcurrencyPolicy:
    """生成の同時実行ポリシー（NFR-15、仮採用）.

    単一のジョブでは判断できないルールのため、ドメインサービスにする。
    """

    MAX_ACTIVE_JOBS = 1

    def ensure_can_start(self, jobs: Iterable[GenerationJob]) -> None:
        """新しい生成を始められるか確認する.

        Args:
            jobs: 判断に使うジョブ（通常は find_active の結果）. 終了したジョブは数えない.

        Raises:
            GenerationAlreadyRunningError: 進行中のジョブが上限以上ある場合.
        """
        active = sum(1 for job in jobs if job.status.is_active)
        if active >= self.MAX_ACTIVE_JOBS:
            raise GenerationAlreadyRunningError(
                "別の生成が実行中です。完了を待ってから再度実行してください"
            )
