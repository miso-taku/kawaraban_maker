"""発行元."""

from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class Publisher:
    """発行元. 前後の空白を除いて1〜30文字（FR-009）."""

    name: str

    DEFAULT_NAME: ClassVar[str] = "時空報知堂"
    MAX_LENGTH: ClassVar[int] = 30

    def __post_init__(self) -> None:
        normalized = self.name.strip()
        if not normalized or len(normalized) > self.MAX_LENGTH:
            raise ValueError(f"発行元は1〜{self.MAX_LENGTH}文字で入力してください")
        object.__setattr__(self, "name", normalized)

    @classmethod
    def default(cls) -> "Publisher":
        return cls(cls.DEFAULT_NAME)
