"""生成ワークフローのポート."""

from abc import ABC, abstractmethod

from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.work.version_draft import VersionDraft


class GenerationFailedError(Exception):
    """ワークフローが利用者向けの失敗理由を決めた失敗（考証の上限・組版で収まらない等）."""

    def __init__(self, reason: FailureReason) -> None:
        super().__init__(reason.message)
        self.reason = reason


class GenerationWorkflow(ABC):
    """生成ジョブの工程（調査 → 方針 → 記事・画像 → 考証 → 組版）を実行する."""

    @abstractmethod
    async def run(self, job: GenerationJob) -> VersionDraft:
        """実行中のジョブを工程どおりに進め、組版済みのバージョンの下書きを返す.

        各工程の開始・利用量はジョブに記録して保存する。保存工程は呼び出し側が行う。

        Raises:
            GenerationFailedError: 考証の上限到達・修正不能、組版で収まらない場合.
            EventNotIdentifiedError / InsufficientSourcesError: 歴史調査で失敗した場合.
            AIServiceError: AIサービスの異常.
            TypesettingError: 組版の失敗.
        """
