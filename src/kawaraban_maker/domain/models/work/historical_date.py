"""歴史上の日付・和暦の日付."""

from dataclasses import dataclass
from enum import Enum

_DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_MAX_WAREKI_DAY = 31


class DatePrecision(Enum):
    """日付の精度."""

    DAY = "day"  # 年月日が判明
    MONTH = "month"  # 年月まで判明
    YEAR = "year"  # 年まで判明
    CIRCA_YEAR = "circa_year"  # 年もおおよそ（「〜年頃」）


def _is_leap_year(year: int) -> bool:
    """先発グレゴリオ暦の閏年判定. 紀元前は天文学的年（紀元前1年 = 0年）で判定する."""
    astronomical = year if year > 0 else year + 1
    return astronomical % 4 == 0 and (astronomical % 100 != 0 or astronomical % 400 == 0)


def _days_in_month(year: int, month: int) -> int:
    if month == 2 and _is_leap_year(year):
        return 29
    return _DAYS_IN_MONTH[month - 1]


@dataclass(frozen=True)
class HistoricalDate:
    """歴史上の日付. グレゴリオ暦（先発）で表す内部の基準日.

    発生地の現地日付を基準とする。紀元前は負の年（紀元前2560年 = -2560）。
    """

    year: int
    precision: DatePrecision
    month: int | None = None
    day: int | None = None

    def __post_init__(self) -> None:
        if self.year == 0:
            raise ValueError("0年は存在しません")
        needs_month = self.precision in (DatePrecision.MONTH, DatePrecision.DAY)
        needs_day = self.precision is DatePrecision.DAY
        if needs_month != (self.month is not None):
            raise ValueError("精度と月の有無が一致しません")
        if needs_day != (self.day is not None):
            raise ValueError("精度と日の有無が一致しません")
        if self.month is not None and not 1 <= self.month <= 12:
            raise ValueError("月は1〜12で指定してください")
        if (
            self.month is not None
            and self.day is not None
            and not 1 <= self.day <= _days_in_month(self.year, self.month)
        ):
            raise ValueError("暦上存在しない日付です")

    @property
    def is_before_common_era(self) -> bool:
        return self.year < 0


@dataclass(frozen=True)
class WarekiDate:
    """和暦の日付. 月日は旧暦（1872年以前）または新暦."""

    era_name: str  # 元号（例: 嘉永）
    era_year: int  # 元号の年（1以上）
    month: int | None = None
    day: int | None = None
    is_leap_month: bool = False

    def __post_init__(self) -> None:
        if not self.era_name.strip():
            raise ValueError("元号は必須です")
        if self.era_year < 1:
            raise ValueError("元号の年は1以上で指定してください")
        if self.month is None and self.day is not None:
            raise ValueError("日を指定する場合は月も指定してください")
        if self.month is None and self.is_leap_month:
            raise ValueError("閏月を指定する場合は月も指定してください")
        if self.month is not None and not 1 <= self.month <= 12:
            raise ValueError("和暦の月日が範囲外です")
        if self.day is not None and not 1 <= self.day <= _MAX_WAREKI_DAY:
            raise ValueError("和暦の月日が範囲外です")
