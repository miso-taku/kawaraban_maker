"""歴史上の日付・和暦の日付のテスト."""

import pytest

from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)


class TestHistoricalDate:
    def test_年月日が判明している日付を作れる(self) -> None:
        date = HistoricalDate(1853, DatePrecision.DAY, 7, 8)

        assert (date.year, date.month, date.day) == (1853, 7, 8)
        assert not date.is_before_common_era

    def test_紀元前は負の年で表す(self) -> None:
        date = HistoricalDate(-2560, DatePrecision.CIRCA_YEAR)

        assert date.is_before_common_era

    def test_0年の場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="0年は存在しません"):
            HistoricalDate(0, DatePrecision.YEAR)

    @pytest.mark.parametrize(
        ("precision", "month", "day"),
        [
            (DatePrecision.DAY, 7, None),
            (DatePrecision.DAY, None, None),
            (DatePrecision.MONTH, None, None),
            (DatePrecision.MONTH, 7, 8),
            (DatePrecision.YEAR, 7, None),
            (DatePrecision.CIRCA_YEAR, None, 8),
        ],
    )
    def test_精度と月日の有無が一致しない場合ValueErrorになる(
        self, precision: DatePrecision, month: int | None, day: int | None
    ) -> None:
        with pytest.raises(ValueError, match="精度と"):
            HistoricalDate(1853, precision, month, day)

    @pytest.mark.parametrize("month", [0, 13])
    def test_月が範囲外の場合ValueErrorになる(self, month: int) -> None:
        with pytest.raises(ValueError, match="月"):
            HistoricalDate(1853, DatePrecision.MONTH, month)

    @pytest.mark.parametrize(
        ("year", "month", "day"), [(1853, 2, 29), (1900, 2, 29), (1853, 4, 31), (1853, 1, 0)]
    )
    def test_暦上存在しない日付の場合ValueErrorになる(
        self, year: int, month: int, day: int
    ) -> None:
        with pytest.raises(ValueError, match="存在しない日付"):
            HistoricalDate(year, DatePrecision.DAY, month, day)

    @pytest.mark.parametrize(("year", "day"), [(2000, 29), (1852, 29), (1853, 28)])
    def test_閏年の2月29日を受け付ける(self, year: int, day: int) -> None:
        assert HistoricalDate(year, DatePrecision.DAY, 2, day).day == day

    def test_紀元前1年は天文学的には0年で閏年として扱う(self) -> None:
        assert HistoricalDate(-1, DatePrecision.DAY, 2, 29).day == 29

    @pytest.mark.parametrize("year", [-2, -4])
    def test_紀元前の平年は2月29日が存在しない(self, year: int) -> None:
        with pytest.raises(ValueError, match="存在しない日付"):
            HistoricalDate(year, DatePrecision.DAY, 2, 29)

    def test_紀元前5年は天文学的には負4年で閏年として扱う(self) -> None:
        assert HistoricalDate(-5, DatePrecision.DAY, 2, 29).day == 29


class TestWarekiDate:
    def test_元号と年と月日を持つ(self) -> None:
        date = WarekiDate("嘉永", 6, 6, 3)

        assert (date.era_name, date.era_year, date.month, date.day) == ("嘉永", 6, 6, 3)
        assert not date.is_leap_month

    def test_年だけの和暦を作れる(self) -> None:
        assert WarekiDate("嘉永", 6).month is None

    def test_元号が空の場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="元号"):
            WarekiDate(" ", 6)

    def test_元号の年が0以下の場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="元号の年"):
            WarekiDate("嘉永", 0)

    @pytest.mark.parametrize(("month", "day"), [(0, None), (13, None), (6, 0), (6, 32)])
    def test_月日が範囲外の場合ValueErrorになる(self, month: int, day: int | None) -> None:
        with pytest.raises(ValueError, match="月日"):
            WarekiDate("嘉永", 6, month, day)

    def test_月がなく日だけある場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="月"):
            WarekiDate("嘉永", 6, None, 3)

    def test_月がなく閏月の場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="閏月"):
            WarekiDate("嘉永", 6, is_leap_month=True)
