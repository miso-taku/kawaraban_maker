"""歴史調査エージェントの構造化出力（AIの出力の形）.

値の範囲の検証はドメインの値オブジェクトに任せる（マッパーで変換するときに検査する）ため、
ここでは型だけを定める。特定不能のときは `identified` 以外が空でもよい。
"""

from pydantic import BaseModel, Field


class LaterDevelopmentOutput(BaseModel):
    """後世の情報（出来事のあとに分かったこと・起きたこと）."""

    description: str = Field(description="後世の情報の説明")
    year: int | None = Field(default=None, description="起きた年（西暦、紀元前は負）。不明なら省略")
    month: int | None = Field(default=None, description="起きた月。不明なら省略")
    day: int | None = Field(default=None, description="起きた日。不明なら省略")
    source_ids: list[str] = Field(default_factory=list, description="根拠にした資料のid（s1…）")


class HistoryResearcherOutput(BaseModel):
    """歴史調査の結果."""

    identified: bool = Field(description="資料から出来事を特定できたか")
    official_name: str = Field(default="", description="出来事の正式名称")
    location: str = Field(default="", description="発生場所")
    summary: str = Field(default="", description="出来事の概要")
    background: str = Field(default="", description="時代背景")
    reporting_year: int | None = Field(
        default=None, description="代表日の年（西暦・グレゴリオ暦、紀元前は負）"
    )
    reporting_month: int | None = Field(default=None, description="代表日の月。不明なら省略")
    reporting_day: int | None = Field(default=None, description="代表日の日。不明なら省略")
    date_is_approximate: bool = Field(default=False, description="年もおおよそ（頃）か")
    reporting_place: str = Field(default="", description="報道地点（原則、出来事の発生地周辺）")
    selection_reason: str = Field(default="", description="代表日を選んだ理由")
    wareki_era: str | None = Field(default=None, description="資料から得た和暦の元号")
    wareki_year: int | None = Field(default=None, description="資料から得た和暦の年")
    wareki_month: int | None = Field(default=None, description="資料から得た和暦（旧暦）の月")
    wareki_day: int | None = Field(default=None, description="資料から得た和暦（旧暦）の日")
    wareki_is_leap_month: bool = Field(default=False, description="和暦の月が閏月か")
    uncertainties: list[str] = Field(default_factory=list, description="日付・場所・史料の不確実性")
    source_ids: list[str] = Field(
        default_factory=list, description="根拠にした資料のid（s1…）。一覧にあるものだけ"
    )
    later_developments: list[LaterDevelopmentOutput] = Field(
        default_factory=list, description="後世の情報"
    )
