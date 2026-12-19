"""AIエージェントのポートに共通の型."""

from collections.abc import Iterable
from dataclasses import dataclass

from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord


@dataclass(frozen=True)
class AgentResult[T]:
    """AIエージェントの出力と、その呼び出しの利用量（NFR-18）."""

    value: T
    usages: tuple[UsageRecord, ...]

    def __init__(self, value: T, usages: Iterable[UsageRecord] = ()) -> None:
        object.__setattr__(self, "value", value)
        object.__setattr__(self, "usages", tuple(usages))


class AIServiceError(Exception):
    """AIサービスの異常（接続失敗・応答の形式不正・認証や課金の問題など）.

    message は利用者に表示するため、APIキー・内部情報を含めない。
    """

    def __init__(self, message: str, retryable: bool) -> None:
        super().__init__(message)
        self.message = message
        self.retryable = retryable
