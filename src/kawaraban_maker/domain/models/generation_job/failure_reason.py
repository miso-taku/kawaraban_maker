"""失敗理由."""

from dataclasses import dataclass

from kawaraban_maker.domain.models.generation_job.job_status import JobStep


@dataclass(frozen=True)
class FailureReason:
    """失敗理由（FR-603）.

    工程に入る前の失敗（起動失敗・起動時の中断ジョブ整理）では工程を持たない。
    メッセージは利用者に表示するため、APIキーや内部情報を入れないのは呼び出し側の責務。
    """

    step: JobStep | None  # 失敗した工程
    message: str  # 利用者向けの説明
    retryable: bool  # 再試行の可否

    def __post_init__(self) -> None:
        if not self.message.strip():
            raise ValueError("失敗理由のメッセージは必須です")
