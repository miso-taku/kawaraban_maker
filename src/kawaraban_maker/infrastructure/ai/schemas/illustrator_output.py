"""絵師エージェントの構造化出力."""

from pydantic import BaseModel, Field


class IllustratorOutput(BaseModel):
    """画像生成指示."""

    prompt: str = Field(description="画像生成AIへの指示（日本語。描く場面・構図・色調）")
