"""記者エージェントの構造化出力."""

from typing import Literal

from pydantic import BaseModel, Field


class ClaimOutput(BaseModel):
    """記事中の記述と、その分類."""

    text: str = Field(description="記事中の記述（記事の文言そのまま、または要点）")
    kind: Literal["fact", "inference", "fiction"] = Field(
        description="fact=史実（資料が裏付ける）、inference=推察、fiction=創作（脚色・表現）"
    )
    target: Literal["title", "headline", "body"] = Field(description="どの構成要素の記述か")
    source_ids: list[str] = Field(
        default_factory=list, description="根拠にした資料のid（s1…）。史実には必須"
    )
    note: str = Field(default="", description="注記（創作の意図、推察の根拠など）")


class ReporterOutput(BaseModel):
    """記事と、その記述の分類."""

    title: str = Field(description="表題")
    headline: str | None = Field(default=None, description="見出し（瓦版のみ）")
    body: str = Field(description="本文（立て札では告知内容）")
    claims: list[ClaimOutput] = Field(description="記事の記述の分類")
