"""TableJapaneseCalendar（元号表による和暦変換）と同梱の元号表のテスト."""

from datetime import date

import pytest

from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.services.issue_date_notation import IssueDateNotation
from kawaraban_maker.domain.services.japanese_calendar import JapaneseCalendar
from kawaraban_maker.infrastructure.calendar.table_japanese_calendar import (
    LINES,
    Era,
    EraTable,
    TableJapaneseCalendar,
    load_era_table,
)

# 改元が旧暦11・12月で開始日が翌年1月のため、元年を開始日の前年にした元号（一般的な元号表の元年）
LUNAR_FIRST_YEARS = {
    "天延": 973,
    "長和": 1012,
    "嘉保": 1094,
    "永長": 1096,
    "建保": 1213,
    "安貞": 1227,
    "徳治": 1306,
    "正平": 1346,
    "寛正": 1460,
    "文禄": 1592,
    "正保": 1644,
    "天保": 1830,
    "弘化": 1844,
    "安政": 1854,
}
# ユリウス暦の12月下旬の改元日が、先発グレゴリオ暦への換算で翌年1月になった元号（元年は出典のまま）
JULIAN_YEAR_END_FIRST_YEARS = {
    "天元": 978,
    "承徳": 1097,
    "元仁": 1224,
    "暦仁": 1238,
    "正中": 1324,
}


@pytest.fixture(scope="module")
def table() -> EraTable:
    return load_era_table()


def _by_name(table: EraTable) -> dict[str, Era]:
    return {era.name: era for era in table.eras}


class TestEra:
    def test_元号名が空ならValueError(self) -> None:
        with pytest.raises(ValueError, match="元号名"):
            Era(name=" ", first_year=701, start=date(701, 5, 7), lines=LINES)

    def test_系統が空ならValueError(self) -> None:
        with pytest.raises(ValueError, match="系統"):
            Era(name="大宝", first_year=701, start=date(701, 5, 7), lines=frozenset())

    def test_未知の系統ならValueError(self) -> None:
        with pytest.raises(ValueError, match="系統"):
            Era(name="大宝", first_year=701, start=date(701, 5, 7), lines=frozenset({"east"}))

    def test_元年が開始日の年と前年以外ならValueError(self) -> None:
        with pytest.raises(ValueError, match="元年"):
            Era(name="大宝", first_year=699, start=date(701, 5, 7), lines=LINES)

    def test_終了日が開始日以前ならValueError(self) -> None:
        with pytest.raises(ValueError, match="終了日"):
            Era(
                name="元中",
                first_year=1384,
                start=date(1384, 5, 26),
                lines=frozenset({"south"}),
                end=date(1384, 5, 26),
            )


class TestBundledEraTable:
    def test_大宝から令和まで(self, table: EraTable) -> None:
        assert table.eras[0].name == "大宝"
        assert table.eras[-1].name == "令和"
        assert len(table.eras) > 240

    def test_出典と暦法が記録されている(self, table: EraTable) -> None:
        assert "元号一覧" in table.source
        assert "oldid=" in table.source
        assert table.calendar == "proleptic_gregorian"
        assert table.notes

    def test_系統ごとに開始日が昇順(self, table: EraTable) -> None:
        for line in LINES:
            starts = [era.start for era in table.eras if line in era.lines]
            assert starts == sorted(starts)
            assert len(starts) == len(set(starts))

    def test_元号名に重複がない(self, table: EraTable) -> None:
        names = [era.name for era in table.eras]
        assert len(names) == len(set(names))

    def test_元年を前年にできるのは開始日が3月2日以前の元号だけ(self, table: EraTable) -> None:
        for era in table.eras:
            if era.first_year == era.start.year - 1:
                assert (era.start.month, era.start.day) <= (3, 2), era.name

    def test_元年が開始日の前年の元号は修正リストと年末の換算分だけ(self, table: EraTable) -> None:
        shifted = {e.name: e.first_year for e in table.eras if e.first_year < e.start.year}
        assert shifted == LUNAR_FIRST_YEARS | JULIAN_YEAR_END_FIRST_YEARS

    def test_年末の換算分は開始日が1月上旬(self, table: EraTable) -> None:
        eras = _by_name(table)
        for name in JULIAN_YEAR_END_FIRST_YEARS:
            assert (eras[name].start.month, eras[name].start.day) <= (1, 10), name

    def test_ユリウス暦の改元日を先発グレゴリオ暦に換算している(self, table: EraTable) -> None:
        eras = _by_name(table)
        assert eras["大宝"].start == date(701, 5, 7)
        assert eras["天正"].start == date(1573, 9, 4)
        assert eras["文禄"].start == date(1593, 1, 10)

    def test_明治の開始日は実際の改元日(self, table: EraTable) -> None:
        assert _by_name(table)["明治"].start == date(1868, 10, 23)

    def test_大宝の元年は和暦を使い始める年と一致する(self, table: EraTable) -> None:
        assert table.eras[0].first_year == IssueDateNotation.FIRST_ERA_YEAR

    def test_南北朝の系統(self, table: EraTable) -> None:
        eras = _by_name(table)
        assert eras["元弘"].lines == frozenset({"south"})
        assert eras["正慶"].lines == frozenset({"north"})
        assert eras["建武"].lines == LINES
        assert eras["延元"].lines == frozenset({"south"})
        assert eras["明徳"].lines == frozenset({"north"})
        assert eras["応永"].lines == LINES

    def test_終了日を持つのは南朝の元中だけ(self, table: EraTable) -> None:
        ended = {era.name: era.end for era in table.eras if era.end is not None}
        assert ended == {"元中": date(1392, 11, 27)}


class TestTableJapaneseCalendar:
    def test_JapaneseCalendarの実装(self) -> None:
        assert isinstance(TableJapaneseCalendar(), JapaneseCalendar)

    def test_元号表を省略すると同梱の元号表を使う(self, table: EraTable) -> None:
        assert TableJapaneseCalendar().eras == table.eras

    def test_元号表を渡せる(self) -> None:
        eras = (Era(name="大宝", first_year=701, start=date(701, 5, 7), lines=LINES),)
        assert TableJapaneseCalendar(eras).eras == eras


@pytest.fixture(scope="module")
def calendar() -> TableJapaneseCalendar:
    return TableJapaneseCalendar()


def _day(year: int, month: int, day: int) -> HistoricalDate:
    return HistoricalDate(year, DatePrecision.DAY, month, day)


def _month(year: int, month: int) -> HistoricalDate:
    return HistoricalDate(year, DatePrecision.MONTH, month)


def _year(year: int, circa: bool = False) -> HistoricalDate:
    return HistoricalDate(year, DatePrecision.CIRCA_YEAR if circa else DatePrecision.YEAR)


def _w(*pairs: tuple[str, int]) -> frozenset[WarekiDate]:
    return frozenset(WarekiDate(name, year) for name, year in pairs)


class TestDayAndMonthPrecision:
    @pytest.mark.parametrize(
        ("date", "expected"),
        [
            (_day(1868, 10, 22), _w(("慶応", 4))),
            (_day(1868, 10, 23), _w(("明治", 1))),
            (_day(1989, 1, 7), _w(("昭和", 64))),
            (_day(1989, 1, 8), _w(("平成", 1))),
            (_day(1969, 7, 20), _w(("昭和", 44))),
            (_day(1853, 7, 8), _w(("嘉永", 6))),
        ],
    )
    def test_改元日の前後と一意な日付(
        self, calendar: TableJapaneseCalendar, date: HistoricalDate, expected: frozenset[WarekiDate]
    ) -> None:
        assert calendar.candidates(date) == expected

    @pytest.mark.parametrize(
        ("date", "expected"),
        [
            (_day(1853, 1, 10), _w(("嘉永", 5))),
            (_day(1853, 1, 20), _w(("嘉永", 5))),
            (_day(1853, 1, 21), _w(("嘉永", 5), ("嘉永", 6))),
            (_day(1853, 2, 10), _w(("嘉永", 5), ("嘉永", 6))),
            (_day(1853, 3, 2), _w(("嘉永", 5), ("嘉永", 6))),
            (_day(1853, 3, 3), _w(("嘉永", 6))),
            (_day(1853, 3, 10), _w(("嘉永", 6))),
            (_month(1853, 1), _w(("嘉永", 5), ("嘉永", 6))),
            (_month(1853, 3), _w(("嘉永", 5), ("嘉永", 6))),
            (_month(1853, 4), _w(("嘉永", 6))),
        ],
    )
    def test_1872年以前の旧暦の年の境目(
        self, calendar: TableJapaneseCalendar, date: HistoricalDate, expected: frozenset[WarekiDate]
    ) -> None:
        assert calendar.candidates(date) == expected

    def test_開始日が翌年1月の元号は元年を旧暦の年で数える(
        self, calendar: TableJapaneseCalendar
    ) -> None:
        assert calendar.candidates(_day(1855, 1, 20)) == _w(("安政", 1))
        assert calendar.candidates(_day(1855, 2, 10)) == _w(("安政", 1), ("安政", 2))

    def test_1873年以降は1月でも当年(self, calendar: TableJapaneseCalendar) -> None:
        assert calendar.candidates(_day(1900, 1, 10)) == _w(("明治", 33))
        assert calendar.candidates(_month(1900, 2)) == _w(("明治", 33))

    def test_月の精度で改元を含む月は両方(self, calendar: TableJapaneseCalendar) -> None:
        assert calendar.candidates(_month(1989, 1)) == _w(("昭和", 64), ("平成", 1))

    def test_南北朝は両系統(self, calendar: TableJapaneseCalendar) -> None:
        assert calendar.candidates(_month(1331, 12)) == _w(("元弘", 1), ("元徳", 3))
        assert calendar.candidates(_day(1350, 6, 1)) == _w(("正平", 5), ("観応", 1))

    def test_元中の終了日の前後(self, calendar: TableJapaneseCalendar) -> None:
        assert calendar.candidates(_day(1392, 11, 26)) == _w(("元中", 9), ("明徳", 3))
        assert calendar.candidates(_day(1392, 11, 27)) == _w(("明徳", 3))
        assert calendar.candidates(_month(1392, 11)) == _w(("元中", 9), ("明徳", 3))
        assert calendar.candidates(_month(1392, 12)) == _w(("明徳", 3))

    def test_合一後は明徳だけ(self, calendar: TableJapaneseCalendar) -> None:
        assert calendar.candidates(_month(1393, 6)) == _w(("明徳", 4))

    @pytest.mark.parametrize(
        ("date", "expected"),
        [
            (_day(701, 5, 6), frozenset()),
            (_day(701, 5, 7), _w(("大宝", 1))),
            (_month(701, 4), frozenset()),
            (_month(701, 5), frozenset()),
            (_month(701, 6), _w(("大宝", 1))),
            (_day(645, 7, 17), frozenset()),
            (_day(-660, 2, 11), frozenset()),
        ],
    )
    def test_大宝より前は空(
        self, calendar: TableJapaneseCalendar, date: HistoricalDate, expected: frozenset[WarekiDate]
    ) -> None:
        assert calendar.candidates(date) == expected


class TestYearPrecision:
    @pytest.mark.parametrize(
        ("year", "expected"),
        [
            (1853, _w(("嘉永", 6))),
            (1854, _w(("嘉永", 7), ("安政", 1))),
            (1855, _w(("安政", 2))),
            (1868, _w(("慶応", 4), ("明治", 1))),
            (1912, _w(("明治", 45), ("大正", 1))),
            (1969, _w(("昭和", 44))),
            (702, _w(("大宝", 2))),
            (701, frozenset()),
            (700, frozenset()),
            (-100, frozenset()),
            (1350, _w(("正平", 5), ("貞和", 6), ("観応", 1))),
            (1390, _w(("元中", 7), ("康応", 2), ("明徳", 1))),
            (1391, _w(("元中", 8), ("明徳", 2))),
            (1392, _w(("元中", 9), ("明徳", 3))),
            (1393, _w(("明徳", 4))),
            (1394, _w(("明徳", 5), ("応永", 1))),
        ],
    )
    def test_年の精度(
        self, calendar: TableJapaneseCalendar, year: int, expected: frozenset[WarekiDate]
    ) -> None:
        assert calendar.candidates(_year(year)) == expected

    def test_年頃の精度は年の精度と同じ候補(self, calendar: TableJapaneseCalendar) -> None:
        assert calendar.candidates(_year(1853, circa=True)) == _w(("嘉永", 6))

    def test_建武の元年は複数候補になる(self, calendar: TableJapaneseCalendar) -> None:
        # 機械的な規則のため実在しない組合せ（元弘4年など）も含みうる. 保守的に広く取る
        candidates = calendar.candidates(_year(1334))

        assert WarekiDate("建武", 1) in candidates
        assert len(candidates) > 1


class TestOutOfRange:
    @pytest.mark.parametrize(
        "date",
        [_month(9999, 12), _day(10000, 1, 1), _month(10000, 5)],
        ids=["9999年12月", "10000年1月1日", "10000年5月"],
    )
    def test_日付の型で表せない年でも例外にならない(
        self, calendar: TableJapaneseCalendar, date: HistoricalDate
    ) -> None:
        assert isinstance(calendar.candidates(date), frozenset)

    def test_10000年以降は空(self, calendar: TableJapaneseCalendar) -> None:
        assert calendar.candidates(_day(10000, 1, 1)) == frozenset()
        assert calendar.candidates(_year(10000)) == frozenset()
