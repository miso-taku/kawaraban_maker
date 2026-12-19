"""バージョンの由来."""

from dataclasses import dataclass
from enum import Enum

from kawaraban_maker.domain.models.shared.medium import ElementKind


class VersionOriginKind(Enum):
    """バージョンがどの操作で作られたか."""

    INITIAL = "initial"  # 新規生成
    REGENERATION = "regeneration"  # 部分再生成
    MANUAL_EDIT = "manual_edit"  # 手動編集
    IMAGE_REPLACEMENT = "image_replacement"  # ローカル画像で差し替え（P1）


@dataclass(frozen=True)
class VersionOrigin:
    """バージョンの由来."""

    kind: VersionOriginKind
    changed_elements: frozenset[ElementKind]  # 変更した構成要素（新規生成は全要素）
    instruction: str | None = None  # 追加指示

    def __post_init__(self) -> None:
        object.__setattr__(self, "changed_elements", frozenset(self.changed_elements))
        if not self.changed_elements:
            raise ValueError("変更した構成要素を1つ以上指定してください")
        instruction = self.instruction.strip() if self.instruction is not None else ""
        object.__setattr__(self, "instruction", instruction or None)
