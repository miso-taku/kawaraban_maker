"""記述と記述の分類."""

from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from kawaraban_maker.domain.models.shared.medium import ElementKind


class ClaimKind(Enum):
    """記述の分類."""

    FACT = "fact"  # 史実: 取得した参考資料が裏付ける
    INFERENCE = "inference"  # 推察: 史実や時代背景から推測できるが確定的でない
    FICTION = "fiction"  # 創作: 脚色、文章表現、架空の布告、挿絵など


@dataclass(frozen=True)
class Claim:
    """記述. 記事中の記述と、史実・推察・創作の分類."""

    text: str
    kind: ClaimKind
    target: ElementKind  # どの構成要素の記述か
    source_ids: tuple[UUID, ...] = ()  # 根拠資料
    note: str = ""  # 注記（創作の意図、推察の根拠など）

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise ValueError("記述の本文は必須です")
        if self.kind is ClaimKind.FACT and not self.source_ids:
            raise ValueError("史実として示す記述には根拠資料が必要です")  # FR-109
        object.__setattr__(self, "source_ids", tuple(self.source_ids))

    @classmethod
    def classified(
        cls,
        text: str,
        kind: ClaimKind,
        target: ElementKind,
        source_ids: tuple[UUID, ...] = (),
        note: str = "",
    ) -> "Claim":
        """AIが分類した記述を作る. 根拠資料のない史実は、推察に落とす（FR-109）."""
        if kind is ClaimKind.FACT and not source_ids:
            reason = "根拠資料を確認できないため推察として扱う"
            return cls(
                text, ClaimKind.INFERENCE, target, (), f"{reason}／{note}" if note else reason
            )
        return cls(text, kind, target, source_ids, note)
