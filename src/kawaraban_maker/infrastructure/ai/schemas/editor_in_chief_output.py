"""編集長エージェントの構造化出力."""

from pydantic import BaseModel, Field


class EditorInChiefOutput(BaseModel):
    """編集方針."""

    angle: str = Field(description="伝え方・切り口")
    key_facts: list[str] = Field(description="記事に採用する事実（報道時点で知りえたものだけ）")
    illustration_direction: str | None = Field(
        default=None, description="挿絵の構図方針（挿絵のある媒体だけ。文字を含めない構図）"
    )
