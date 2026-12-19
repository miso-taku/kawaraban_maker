"""編集方針."""

from dataclasses import dataclass

from kawaraban_maker.domain.models.shared.medium import Medium, MediumSpec


@dataclass(frozen=True)
class EditorialPlan:
    """編集方針. 編集長エージェントが決める、採用する事実・伝え方・挿絵の構図方針.

    生成ジョブの途中成果物で、作品には保存しない。
    """

    medium: Medium
    angle: str  # 伝え方・切り口
    key_facts: tuple[str, ...]  # 採用する事実
    illustration_direction: str | None  # 挿絵の構図方針（挿絵のある媒体だけ）

    def __post_init__(self) -> None:
        object.__setattr__(self, "key_facts", tuple(self.key_facts))
        if not self.angle.strip():
            raise ValueError("伝え方は必須です")
        if not self.key_facts or any(not fact.strip() for fact in self.key_facts):
            raise ValueError("採用する事実を1件以上、空でない文で指定してください")
        if MediumSpec.of(self.medium).has_illustration:
            if not (self.illustration_direction and self.illustration_direction.strip()):
                raise ValueError("挿絵のある媒体では挿絵の構図方針が必要です")
        elif self.illustration_direction is not None:
            raise ValueError("挿絵のない媒体は挿絵の構図方針を持ちません")
