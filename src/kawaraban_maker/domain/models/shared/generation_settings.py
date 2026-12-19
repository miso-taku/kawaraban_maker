"""生成設定."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from types import MappingProxyType

from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher


def _normalize_instruction(instruction: str | None) -> str | None:
    if instruction is None:
        return None
    normalized = instruction.strip()
    return normalized or None


@dataclass(frozen=True)
class GenerationSettings:
    """生成設定. 再編集・再現に必要な入力値と使用モデル（FR-405）.

    マッピングは生成時にコピーし、読み取り専用で保持する。
    """

    event_query: EventQuery
    medium: Medium
    publisher: Publisher
    additional_instruction: str | None
    model_names: Mapping[str, str]  # 役割（reporter 等）ごとの使用モデル
    prompt_versions: Mapping[str, str]  # 役割ごとのプロンプトのバージョン

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "additional_instruction", _normalize_instruction(self.additional_instruction)
        )
        object.__setattr__(self, "model_names", MappingProxyType(dict(self.model_names)))
        object.__setattr__(self, "prompt_versions", MappingProxyType(dict(self.prompt_versions)))

    def __hash__(self) -> int:
        return hash(
            (
                self.event_query,
                self.medium,
                self.publisher,
                self.additional_instruction,
                frozenset(self.model_names.items()),
                frozenset(self.prompt_versions.items()),
            )
        )

    def __deepcopy__(self, memo: dict[int, object]) -> "GenerationSettings":
        return self  # 不変な値オブジェクトなので複製しなくてよい

    def with_instruction(self, instruction: str | None) -> "GenerationSettings":
        """追加指示だけを差し替えた設定を返す."""
        return replace(self, additional_instruction=instruction)
