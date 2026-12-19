"""歴史考証エージェントの構造化出力."""

from pydantic import BaseModel, Field


class FindingOutput(BaseModel):
    """指摘."""

    item: str = Field(description="品質項目（QA-11〜QA-18）")
    target: str | None = Field(
        default=None,
        description="修正が必要な構成要素（title・headline・body・illustration）。全体なら空",
    )
    description: str = Field(description="何がどう問題か。修正の手がかりになるよう具体的に")
    fixable: bool = Field(description="対象の文章・挿絵の作り直しで解消できる見込みがあるか")


class HistoricalReviewerOutput(BaseModel):
    """考証の結果. 項目別の合否・点数と指摘（合否の判定は行わない）."""

    qa11: bool = Field(description="QA-11 史実との整合性: 裏付けのない断定がなく、資料と矛盾しない")
    qa12: bool = Field(description="QA-12 報道時点: 報道時点より未来の情報が混じっていない")
    qa13: bool = Field(description="QA-13 史実と創作の区別: 創作を史実として扱っていない")
    qa14: bool = Field(description="QA-14 参考資料の妥当性: 取得した資料が重要な事実を裏付ける")
    qa15: int | None = Field(default=None, description="QA-15 媒体との整合性（0〜100）")
    qa16: int | None = Field(default=None, description="QA-16 文体（0〜100）")
    qa17: int | None = Field(
        default=None, description="QA-17 挿絵の妥当性（0〜100）。挿絵がなければ空"
    )
    qa18: int | None = Field(default=None, description="QA-18 デザイン・記事の魅力（0〜100）")
    findings: list[FindingOutput] = Field(default_factory=list, description="指摘")
