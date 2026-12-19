"""発行日の表記（FR-105, FR-112、functional-design.md 5.2節）."""

from dataclasses import dataclass

from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.issue_date import IssueDate
from kawaraban_maker.domain.services.japanese_calendar import JapaneseCalendar
from kawaraban_maker.domain.services.kanji_numeral import to_digit_kanji, to_positional_kanji

NOTE_NO_ERA = "元号表で和暦に変換できないため西暦で表記した"
NOTE_AMBIGUOUS_ERA = "元号が一意に決まらないため西暦で表記した"
NOTE_LUNAR_DATE_UNKNOWN = "1872年以前の旧暦の月日は資料から得られないため、年までの和暦で表記した"


@dataclass(frozen=True)
class IssueDateNotationResult:
    """発行日の表記結果. 表記の理由は歴史調査の不確実性に追記する（呼び出し側の責務）."""

    issue_date: IssueDate
    note: str | None = None  # 表記の理由（和暦をそのまま使えた場合は None）

    def __post_init__(self) -> None:
        if self.note is not None and not self.note.strip():
            raise ValueError("表記の理由が空です")


def _circa_suffix(date: HistoricalDate) -> str:
    return "頃" if date.precision is DatePrecision.CIRCA_YEAR else ""


def _western_text(date: HistoricalDate) -> str:
    """西暦・紀元前の年だけの表記（月日は付けない）."""
    if date.is_before_common_era:
        return f"紀元前{to_digit_kanji(-date.year)}年{_circa_suffix(date)}"
    return f"西暦{to_digit_kanji(date.year)}年{_circa_suffix(date)}"


def _wareki_text(wareki: WarekiDate, date: HistoricalDate) -> str:
    """和暦の表記. 基準日の精度より細かい月日は付けない."""
    year = "元" if wareki.era_year == 1 else to_positional_kanji(wareki.era_year)
    text = f"{wareki.era_name}{year}年"
    if wareki.month is not None and date.month is not None:
        leap = "閏" if wareki.is_leap_month else ""
        text += f"{leap}{to_positional_kanji(wareki.month)}月"
        if wareki.day is not None and date.day is not None:
            text += f"{to_positional_kanji(wareki.day)}日"
    return text + _circa_suffix(date)


def _era_year_of(wareki: WarekiDate) -> WarekiDate:
    """和暦から元号と年だけを取り出す（候補との照合用）."""
    return WarekiDate(wareki.era_name, wareki.era_year)


def _hint_mismatch_note(hint: WarekiDate, date: HistoricalDate) -> str:
    year = "元" if hint.era_year == 1 else str(hint.era_year)
    return (
        f"資料の和暦（{hint.era_name}{year}年）が基準日（西暦{date.year}年）の"
        "元号・年と一致しないため採用しなかった"
    )


class IssueDateNotation:
    """発行日の表記を決めるドメインサービス."""

    FIRST_ERA_YEAR = 701  # 大宝. これより前は和暦を使わない［仮採用: TBD-19］
    NEW_CALENDAR_YEAR = 1873  # 明治6年の改暦. これより前の月日は旧暦

    def __init__(self, calendar: JapaneseCalendar) -> None:
        self._calendar = calendar

    def notate(
        self, date: HistoricalDate, wareki_hint: WarekiDate | None = None
    ) -> IssueDateNotationResult:
        """基準日と資料の和暦から、作品上の発行日の表記を決める.

        手順（functional-design.md 5.2節）:
            1. 大宝より前は西暦・紀元前の年で表記する（資料の和暦は使わない）.
            2. 資料の和暦が、基準日に当たりうる元号・年の候補の1つと一致すれば採用する.
            3. 資料の和暦を使わない場合、候補がちょうど1つならその元号・年で表記する.
            4. 候補が0個・2個以上なら西暦の年で表記する.
            月日は1873年以降なら基準日から、1872年以前なら資料の和暦からだけ表記し、
            基準日の精度より細かい月日は表記しない.

        Args:
            date: 内部の基準日.
            wareki_hint: 資料から得た和暦（なければ None）.

        Returns:
            発行日と、表記の理由（和暦をそのまま使えた場合は None）.
        """
        if date.year < self.FIRST_ERA_YEAR:
            return IssueDateNotationResult(IssueDate(date, _western_text(date)))
        candidates = self._calendar.candidates(date)
        notes: list[str] = []
        if wareki_hint is not None:
            if _era_year_of(wareki_hint) in candidates:
                return self._adopt(date, wareki_hint, notes)
            notes.append(_hint_mismatch_note(wareki_hint, date))
        if len(candidates) == 1:
            (era_year,) = candidates
            return self._adopt(date, era_year, notes)
        notes.append(NOTE_NO_ERA if not candidates else NOTE_AMBIGUOUS_ERA)
        return IssueDateNotationResult(IssueDate(date, _western_text(date)), "。".join(notes))

    def _adopt(
        self, date: HistoricalDate, wareki: WarekiDate, notes: list[str]
    ) -> IssueDateNotationResult:
        """和暦で表記する. 1872年以前で基準日に月があるのに旧暦の月がなければ理由を足す."""
        if date.year < self.NEW_CALENDAR_YEAR and date.month is not None and wareki.month is None:
            notes.append(NOTE_LUNAR_DATE_UNKNOWN)
        return self._result(date, self._with_month_day(date, wareki), notes)

    def _with_month_day(self, date: HistoricalDate, wareki: WarekiDate) -> WarekiDate:
        """1873年以降は基準日の月日（新暦）を使う. それより前は和暦の月日（旧暦）のまま."""
        if date.year < self.NEW_CALENDAR_YEAR:
            return wareki
        return WarekiDate(wareki.era_name, wareki.era_year, date.month, date.day)

    @staticmethod
    def _result(
        date: HistoricalDate, wareki: WarekiDate, notes: list[str]
    ) -> IssueDateNotationResult:
        note = "。".join(notes) or None
        return IssueDateNotationResult(IssueDate(date, _wareki_text(wareki, date)), note)
