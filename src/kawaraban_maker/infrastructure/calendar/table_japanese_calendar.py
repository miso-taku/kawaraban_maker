"""元号表による和暦変換（JapaneseCalendar の実装）."""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import MAXYEAR, MINYEAR, date, timedelta
from functools import cache
from importlib import resources
from typing import Any

from kawaraban_maker.domain.models.work.historical_date import (
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.services.japanese_calendar import JapaneseCalendar

SOUTH = "south"
NORTH = "north"
LINES = frozenset({SOUTH, NORTH})  # 南北朝以外の元号は両方の系統に属する

_ERA_TABLE_FILE = "eras.json"
NEW_CALENDAR_YEAR = 1873  # 明治6年の改暦. これより前は旧暦の年と西暦の年がずれうる
# 旧暦の正月が入りうる先発グレゴリオ暦の範囲（月, 日）［仮採用: TBD-19］
_LUNAR_NEW_YEAR_EARLIEST = (1, 21)
_LUNAR_NEW_YEAR_LATEST = (3, 2)
_LAST_MONTH_WITH_LUNAR_NEW_YEAR = 3


def _period(year: int, month: int, day: int | None) -> tuple[date, date]:
    """日・月の精度の基準日が表す期間（開始日, 終了日）. 月の精度はその月の初日〜末日."""
    if day is not None:
        return date(year, month, day), date(year, month, day)
    if month == 12:
        return date(year, 12, 1), date(year, 12, 31)
    return date(year, month, 1), date(year, month + 1, 1) - timedelta(days=1)


def _lunar_years(target: HistoricalDate) -> tuple[int, ...]:
    """基準日が当たりうる旧暦の年. 1873年以降と年の精度は西暦の年と同じ."""
    year = target.year
    if year >= NEW_CALENDAR_YEAR or target.month is None:
        return (year,)
    if target.day is None:
        return (year - 1, year) if target.month <= _LAST_MONTH_WITH_LUNAR_NEW_YEAR else (year,)
    month_day = (target.month, target.day)
    if month_day < _LUNAR_NEW_YEAR_EARLIEST:
        return (year - 1,)
    if month_day > _LUNAR_NEW_YEAR_LATEST:
        return (year,)
    return (year - 1, year)


@dataclass(frozen=True)
class Era:
    """元号表の1行. 開始日は先発グレゴリオ暦."""

    name: str
    first_year: int  # 元年の西暦年（旧暦の年）
    start: date  # 改元日
    lines: frozenset[str]  # 属する系統（南朝・北朝）
    end: date | None = None  # 系統が途切れる日（南朝の元中だけ）

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("元号名は必須です")
        if not self.lines or not self.lines <= LINES:
            raise ValueError(f"系統は {sorted(LINES)} から指定してください: {self.name}")
        if self.first_year not in (self.start.year, self.start.year - 1):
            raise ValueError(f"元年は開始日の年またはその前年にしてください: {self.name}")
        if self.end is not None and self.end <= self.start:
            raise ValueError(f"終了日は開始日より後にしてください: {self.name}")


@dataclass(frozen=True)
class EraTable:
    """同梱の元号表. 出典と換算方法を持つ."""

    source: str
    calendar: str
    notes: tuple[str, ...]
    eras: tuple[Era, ...]


def _era_from_json(row: dict[str, Any]) -> Era:
    end = row.get("end")
    return Era(
        name=row["name"],
        first_year=row["first_year"],
        start=date.fromisoformat(row["start"]),
        lines=frozenset(row["lines"]),
        end=date.fromisoformat(end) if end is not None else None,
    )


@cache
def load_era_table() -> EraTable:
    """パッケージに同梱した元号表を読み込む（初回だけ読み、以後は同じ結果を返す）."""
    text = resources.files(__package__).joinpath("data", _ERA_TABLE_FILE).read_text("utf-8")
    document = json.loads(text)
    return EraTable(
        source=document["source"],
        calendar=document["calendar"],
        notes=tuple(document["notes"]),
        eras=tuple(_era_from_json(row) for row in document["eras"]),
    )


class TableJapaneseCalendar(JapaneseCalendar):
    """元号表による和暦変換."""

    def __init__(self, eras: Sequence[Era] | None = None) -> None:
        self._eras = tuple(eras) if eras is not None else load_era_table().eras
        self._by_line = {
            line: tuple(era for era in self._eras if line in era.lines) for line in LINES
        }

    @property
    def eras(self) -> tuple[Era, ...]:
        return self._eras

    def candidates(self, target: HistoricalDate) -> frozenset[WarekiDate]:
        """基準日に当たりうる元号と年. 南朝・北朝の系統ごとに求めた和集合.

        紀元前と、日付の型（datetime.date）で表せない10000年以降は空。
        """
        if not MINYEAR <= target.year <= MAXYEAR:
            return frozenset()
        if target.month is not None:
            eras = self._eras_in_period(*_period(target.year, target.month, target.day))
        else:
            eras = self._eras_in_year(target.year)
        return frozenset(
            WarekiDate(era.name, lunar_year - era.first_year + 1)
            for era in eras
            for lunar_year in _lunar_years(target)
            if lunar_year >= era.first_year
        )

    def _eras_in_period(self, first: date, last: date) -> list[Era]:
        """期間の開始時点で有効な元号と、期間内に始まる元号（系統ごと）. 大宝より前は空."""
        if not self._eras or first < self._eras[0].start:
            return []
        found: list[Era] = []
        for line_eras in self._by_line.values():
            current = [era for era in line_eras if era.start <= first][
                -1:
            ]  # 最後の1件（なければ空）
            found += [era for era in current if era.end is None or first < era.end]
            found += [era for era in line_eras if first < era.start <= last]
        return found

    def _eras_in_year(self, year: int) -> list[Era]:
        """旧暦の年の初めに有効な元号と、年の途中で始まる元号（系統ごと）.

        年の初めの元号がない年（701年。大宝は年の途中で始まる）は一意に決まらないため空。
        終了日のある元号（南朝の元中）は、終了日の年より後の年では候補にしない。
        """
        if not any(era.first_year < year for era in self._eras):
            return []
        found: list[Era] = []
        for line_eras in self._by_line.values():
            current = [era for era in line_eras if era.first_year < year][-1:]  # 最後の1件
            found += [era for era in current if era.end is None or era.end.year >= year]
            found += [era for era in line_eras if era.first_year == year]
        return found
