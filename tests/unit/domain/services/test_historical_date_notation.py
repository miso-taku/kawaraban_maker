"""歴史解説の日付表記（HistoricalDateNotation）のテスト."""

import pytest

from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.services.historical_date_notation import (
    to_wareki_text,
    to_western_text,
    to_western_text_with_wareki,
)


class Test西暦表記:
    @pytest.mark.parametrize(
        ("date", "expected"),
        [
            (HistoricalDate(1853, DatePrecision.DAY, 7, 8), "1853年7月8日"),
            (HistoricalDate(1853, DatePrecision.MONTH, 7), "1853年7月"),
            (HistoricalDate(1853, DatePrecision.YEAR), "1853年"),
            (HistoricalDate(1853, DatePrecision.CIRCA_YEAR), "1853年頃"),
            (HistoricalDate(-2560, DatePrecision.YEAR), "紀元前2560年"),
            (HistoricalDate(-2560, DatePrecision.CIRCA_YEAR), "紀元前2560年頃"),
            (HistoricalDate(1, DatePrecision.DAY, 1, 1), "1年1月1日"),
        ],
    )
    def test_精度に応じた表記になる(self, date: HistoricalDate, expected: str) -> None:
        assert to_western_text(date) == expected

    def test_紀元前の年月日も表記できる(self) -> None:
        date = HistoricalDate(-44, DatePrecision.DAY, 3, 15)

        assert to_western_text(date) == "紀元前44年3月15日"


class Test和暦表記:
    @pytest.mark.parametrize(
        ("wareki", "expected"),
        [
            (WarekiDate("嘉永", 6, 6, 3), "嘉永6年6月3日"),
            (WarekiDate("嘉永", 6, 6), "嘉永6年6月"),
            (WarekiDate("嘉永", 6), "嘉永6年"),
            (WarekiDate("嘉永", 1), "嘉永元年"),
            (WarekiDate("嘉永", 6, 6, 3, is_leap_month=True), "嘉永6年閏6月3日"),
        ],
    )
    def test_月日の有無と閏月を表記に反映する(self, wareki: WarekiDate, expected: str) -> None:
        assert to_wareki_text(wareki) == expected


class Test西暦と和暦の併記:
    def test_和暦があれば括弧で併記する(self) -> None:
        date = HistoricalDate(1853, DatePrecision.DAY, 7, 8)

        text = to_western_text_with_wareki(date, WarekiDate("嘉永", 6, 6, 3))

        assert text == "1853年7月8日（嘉永6年6月3日）"

    def test_和暦がなければ西暦だけを返す(self) -> None:
        date = HistoricalDate(1853, DatePrecision.YEAR)

        assert to_western_text_with_wareki(date, None) == "1853年"
