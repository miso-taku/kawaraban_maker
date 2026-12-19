"""出来事名（ユーザーが入力した出来事）."""

from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class EventQuery:
    """出来事名. 前後の空白を除いて1〜200文字（FR-008）."""

    text: str

    MAX_LENGTH: ClassVar[int] = 200

    def __post_init__(self) -> None:
        normalized = self.text.strip()
        if not normalized:
            raise ValueError("出来事を入力してください")
        if len(normalized) > self.MAX_LENGTH:
            raise ValueError(f"出来事は{self.MAX_LENGTH}文字以内で入力してください")
        object.__setattr__(self, "text", normalized)
