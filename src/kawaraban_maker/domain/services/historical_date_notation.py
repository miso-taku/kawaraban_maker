"""歴史解説に表示する日付の表記（functional-design.md 8.5節）.

作品本体の発行日は和暦だけで表記する（FR-105、`IssueDateNotation`）。ここは、歴史解説で
現代の視点から西暦を示すための表記で、暦の計算はしない。
"""

from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)


def to_western_text(date: HistoricalDate) -> str:
    """西暦の表記. 精度までを示し、紀元前は「紀元前」を付ける."""
    prefix = "紀元前" if date.is_before_common_era else ""
    text = f"{prefix}{abs(date.year)}年"
    if date.month is not None:
        text += f"{date.month}月"
    if date.day is not None:
        text += f"{date.day}日"
    if date.precision is DatePrecision.CIRCA_YEAR:
        text += "頃"
    return text


def to_wareki_text(wareki: WarekiDate) -> str:
    """和暦の表記. 元年は「元年」、月日がなければ年までにする."""
    year = "元" if wareki.era_year == 1 else str(wareki.era_year)
    text = f"{wareki.era_name}{year}年"
    if wareki.month is not None:
        leap = "閏" if wareki.is_leap_month else ""
        text += f"{leap}{wareki.month}月"
    if wareki.day is not None:
        text += f"{wareki.day}日"
    return text


def to_western_text_with_wareki(date: HistoricalDate, wareki: WarekiDate | None) -> str:
    """西暦の表記に、資料から得た和暦があれば括弧で併記する."""
    western = to_western_text(date)
    if wareki is None:
        return western
    return f"{western}（{to_wareki_text(wareki)}）"
