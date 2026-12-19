"""生成を始めるユースケースの入力."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class NewWorkRequest:
    """新規生成の入力（未検証）. 発行元・媒体は省略時に初期値を使う（FR-009）."""

    event: str
    publisher: str | None = None
    medium: str | None = None


@dataclass(frozen=True)
class RegenerationRequest:
    """部分再生成の入力（未検証）. 対象の構成要素は名前（title・body・background など）."""

    work_id: UUID
    number: int
    element: str
    instruction: str | None = None
