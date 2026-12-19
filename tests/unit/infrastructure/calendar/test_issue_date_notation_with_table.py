"""元号表（TableJapaneseCalendar）と発行日の表記（IssueDateNotation）の組み合わせのテスト."""

import pytest

from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.services.issue_date_notation import (
    NOTE_AMBIGUOUS_ERA,
    NOTE_LUNAR_DATE_UNKNOWN,
    NOTE_NO_ERA,
    IssueDateNotation,
)
from kawaraban_maker.infrastructure.calendar.table_japanese_calendar import TableJapaneseCalendar


@pytest.fixture(scope="module")
def notation() -> IssueDateNotation:
    return IssueDateNotation(TableJapaneseCalendar())


class TestGlossaryExamples:
    """glossary.md 6.2節の表記例."""

    def test_資料の和暦がある日付(self, notation: IssueDateNotation) -> None:
        result = notation.notate(
            HistoricalDate(1853, DatePrecision.DAY, 7, 8), WarekiDate("嘉永", 6, 6, 3)
        )

        assert result.issue_date.display_text == "嘉永六年六月三日"
        assert result.note is None

    def test_資料の和暦がない年(self, notation: IssueDateNotation) -> None:
        result = notation.notate(HistoricalDate(1853, DatePrecision.YEAR))

        assert result.issue_date.display_text == "嘉永六年"
        assert result.note is None

    def test_1873年以降の日付(self, notation: IssueDateNotation) -> None:
        result = notation.notate(HistoricalDate(1969, DatePrecision.DAY, 7, 20))

        assert result.issue_date.display_text == "昭和四十四年七月二十日"
        assert result.note is None

    def test_紀元前の年頃(self, notation: IssueDateNotation) -> None:
        result = notation.notate(HistoricalDate(-2560, DatePrecision.CIRCA_YEAR))

        assert result.issue_date.display_text == "紀元前二五六〇年頃"
        assert result.note is None

    def test_大宝より前の年(self, notation: IssueDateNotation) -> None:
        result = notation.notate(HistoricalDate(600, DatePrecision.YEAR))

        assert result.issue_date.display_text == "西暦六〇〇年"
        assert result.note is None


class TestEraBoundaries:
    @pytest.mark.parametrize("year", [1868, 1912])
    def test_改元の年は西暦で表記する(self, notation: IssueDateNotation, year: int) -> None:
        result = notation.notate(HistoricalDate(year, DatePrecision.YEAR))

        assert result.issue_date.display_text.startswith("西暦")
        assert result.note == NOTE_AMBIGUOUS_ERA

    def test_明治の改元日は明治元年(self, notation: IssueDateNotation) -> None:
        result = notation.notate(HistoricalDate(1868, DatePrecision.DAY, 10, 23))

        assert result.issue_date.display_text == "明治元年"
        assert result.note == NOTE_LUNAR_DATE_UNKNOWN

    def test_改元前の資料の明治元年は採用しない(self, notation: IssueDateNotation) -> None:
        result = notation.notate(
            HistoricalDate(1868, DatePrecision.MONTH, 5), WarekiDate("明治", 1)
        )

        assert result.issue_date.display_text == "慶応四年"
        assert result.note is not None
        assert "採用しなかった" in result.note

    def test_大宝の元年は和暦に変換できない(self, notation: IssueDateNotation) -> None:
        result = notation.notate(HistoricalDate(701, DatePrecision.YEAR))

        assert result.issue_date.display_text == "西暦七〇一年"
        assert result.note == NOTE_NO_ERA

    def test_旧暦の年の境目は西暦で表記する(self, notation: IssueDateNotation) -> None:
        result = notation.notate(HistoricalDate(1853, DatePrecision.DAY, 2, 10))

        assert result.issue_date.display_text == "西暦一八五三年"
        assert result.note == NOTE_AMBIGUOUS_ERA
