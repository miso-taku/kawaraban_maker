"""和暦変換のインターフェースと発行日の表記のテスト."""

import pytest

from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.issue_date import IssueDate
from kawaraban_maker.domain.services.issue_date_notation import (
    NOTE_LUNAR_DATE_UNKNOWN,
    IssueDateNotation,
    IssueDateNotationResult,
)
from kawaraban_maker.domain.services.japanese_calendar import JapaneseCalendar
from tests.fakes.fake_japanese_calendar import FakeJapaneseCalendar


def test_和暦変換の抽象クラスは直接インスタンス化できない() -> None:
    with pytest.raises(TypeError):
        JapaneseCalendar()  # type: ignore[abstract]


def test_フェイクの和暦変換は与えた候補を返し_ない日付は空を返す() -> None:
    date = HistoricalDate(1853, DatePrecision.YEAR)
    calendar = FakeJapaneseCalendar({date: [WarekiDate("嘉永", 6)]})

    assert calendar.candidates(date) == {WarekiDate("嘉永", 6)}
    assert calendar.candidates(HistoricalDate(1854, DatePrecision.YEAR)) == frozenset()


def _year(year: int, circa: bool = False) -> HistoricalDate:
    return HistoricalDate(year, DatePrecision.CIRCA_YEAR if circa else DatePrecision.YEAR)


def _notate(
    date: HistoricalDate,
    hint: WarekiDate | None = None,
    candidates: tuple[WarekiDate, ...] = (),
) -> IssueDateNotationResult:
    calendar = FakeJapaneseCalendar({date: candidates})
    return IssueDateNotation(calendar).notate(date, hint)


class TestIssueDateNotationResult:
    @pytest.mark.parametrize("note", ["", "  "])
    def test_理由が空文字の場合ValueErrorになる(self, note: str) -> None:
        issue_date = IssueDate(_year(600), "西暦六〇〇年")

        with pytest.raises(ValueError, match="理由"):
            IssueDateNotationResult(issue_date, note)


class TestWithoutWareki:
    @pytest.mark.parametrize(
        ("date", "expected"),
        [
            (_year(-2560, circa=True), "紀元前二五六〇年頃"),
            (_year(-1), "紀元前一年"),
            (_year(600), "西暦六〇〇年"),
            (_year(700, circa=True), "西暦七〇〇年頃"),
            (HistoricalDate(600, DatePrecision.DAY, 7, 1), "西暦六〇〇年"),
        ],
    )
    def test_大宝より前は和暦を使わず西暦または紀元前の年で表記する(
        self, date: HistoricalDate, expected: str
    ) -> None:
        result = _notate(date)

        assert result.issue_date == IssueDate(date, expected)
        assert result.note is None

    def test_元号の候補がない場合は西暦の年で表記し理由を返す(self) -> None:
        result = _notate(HistoricalDate(1350, DatePrecision.DAY, 5, 1))

        assert result.issue_date.display_text == "西暦一三五〇年"
        assert result.note == "元号表で和暦に変換できないため西暦で表記した"

    def test_元号の候補が複数ある場合は西暦の年で表記し理由を返す(self) -> None:
        result = _notate(
            _year(1912, circa=True),
            candidates=(WarekiDate("明治", 45), WarekiDate("大正", 1)),
        )

        assert result.issue_date.display_text == "西暦一九一二年頃"
        assert result.note == "元号が一意に決まらないため西暦で表記した"


class TestSingleCandidate:
    @pytest.mark.parametrize(
        ("date", "candidate", "expected"),
        [
            (
                HistoricalDate(1969, DatePrecision.DAY, 7, 20),
                WarekiDate("昭和", 44),
                "昭和四十四年七月二十日",
            ),
            (
                HistoricalDate(1989, DatePrecision.DAY, 1, 8),
                WarekiDate("平成", 1),
                "平成元年一月八日",
            ),
            (
                HistoricalDate(1969, DatePrecision.MONTH, 7),
                WarekiDate("昭和", 44),
                "昭和四十四年七月",
            ),
            (_year(1969), WarekiDate("昭和", 44), "昭和四十四年"),
            (_year(1969, circa=True), WarekiDate("昭和", 44), "昭和四十四年頃"),
            (
                HistoricalDate(1873, DatePrecision.DAY, 1, 1),
                WarekiDate("明治", 6),
                "明治六年一月一日",
            ),
        ],
    )
    def test_1873年以降は精度に合わせて基準日の月日を和暦で表記する(
        self, date: HistoricalDate, candidate: WarekiDate, expected: str
    ) -> None:
        result = _notate(date, candidates=(candidate,))

        assert result.issue_date == IssueDate(date, expected)
        assert result.note is None

    def test_1872年以前の年の精度は和暦の年で表記し理由はない(self) -> None:
        result = _notate(_year(1853), candidates=(WarekiDate("嘉永", 6),))

        assert result.issue_date.display_text == "嘉永六年"
        assert result.note is None

    def test_1872年以前の年頃の精度は頃を付ける(self) -> None:
        result = _notate(_year(1600, circa=True), candidates=(WarekiDate("慶長", 5),))

        assert result.issue_date.display_text == "慶長五年頃"

    @pytest.mark.parametrize(
        "date",
        [
            HistoricalDate(1853, DatePrecision.DAY, 7, 8),
            HistoricalDate(1872, DatePrecision.MONTH, 12),
        ],
    )
    def test_1872年以前で資料の和暦がなければ月日を補作せず年までにし理由を返す(
        self, date: HistoricalDate
    ) -> None:
        result = _notate(date, candidates=(WarekiDate("嘉永", 6),))

        assert result.issue_date.display_text == "嘉永六年"
        assert (
            result.note == "1872年以前の旧暦の月日は資料から得られないため、年までの和暦で表記した"
        )


KUROFUNE = HistoricalDate(1853, DatePrecision.DAY, 7, 8)
KAEI_6 = WarekiDate("嘉永", 6)


class TestWarekiHint:
    def test_候補と一致する資料の和暦は旧暦の月日まで採用する(self) -> None:
        result = _notate(KUROFUNE, WarekiDate("嘉永", 6, 6, 3), (KAEI_6,))

        assert result.issue_date == IssueDate(KUROFUNE, "嘉永六年六月三日")
        assert result.note is None

    def test_候補が複数でも資料の和暦が候補の1つと一致すれば採用する(self) -> None:
        date = HistoricalDate(1854, DatePrecision.DAY, 1, 30)
        hint = WarekiDate("嘉永", 7, 1, 2)

        result = _notate(date, hint, (WarekiDate("嘉永", 6), WarekiDate("嘉永", 7)))

        assert result.issue_date.display_text == "嘉永七年一月二日"
        assert result.note is None

    @pytest.mark.parametrize(
        ("date", "expected"),
        [
            (_year(1853), "嘉永六年"),
            (_year(1853, circa=True), "嘉永六年頃"),
            (HistoricalDate(1853, DatePrecision.MONTH, 7), "嘉永六年六月"),
        ],
    )
    def test_基準日の精度より細かい資料の月日は表記しない(
        self, date: HistoricalDate, expected: str
    ) -> None:
        result = _notate(date, WarekiDate("嘉永", 6, 6, 3), (KAEI_6,))

        assert result.issue_date.display_text == expected

    def test_資料の和暦に日がなければ月までにする(self) -> None:
        result = _notate(KUROFUNE, WarekiDate("嘉永", 6, 6), (KAEI_6,))

        assert result.issue_date.display_text == "嘉永六年六月"

    def test_閏月を表記する(self) -> None:
        date = HistoricalDate(1860, DatePrecision.DAY, 5, 1)
        hint = WarekiDate("万延", 1, 3, 11, is_leap_month=True)

        result = _notate(date, hint, (WarekiDate("万延", 1),))

        assert result.issue_date.display_text == "万延元年閏三月十一日"

    def test_1873年以降は資料の和暦の元号と年を採用し月日は基準日から表記する(self) -> None:
        date = HistoricalDate(1912, DatePrecision.DAY, 7, 30)
        hint = WarekiDate("大正", 1, 7, 31)

        result = _notate(date, hint, (WarekiDate("明治", 45), WarekiDate("大正", 1)))

        assert result.issue_date.display_text == "大正元年七月三十日"

    def test_1873年以降の年の精度で改元の年でも資料の和暦があれば和暦にする(self) -> None:
        result = _notate(
            _year(1912), WarekiDate("大正", 1), (WarekiDate("明治", 45), WarekiDate("大正", 1))
        )

        assert result.issue_date.display_text == "大正元年"
        assert result.note is None

    def test_候補と一致しない資料の和暦は採用せず理由を返す(self) -> None:
        result = _notate(_year(1853), WarekiDate("安政", 1), (KAEI_6,))

        assert result.issue_date.display_text == "嘉永六年"
        assert result.note == (
            "資料の和暦（安政元年）が基準日（西暦1853年）の元号・年と一致しないため採用しなかった"
        )

    def test_月日のない資料の和暦を1872年以前の月日の基準日に採用すると理由を返す(self) -> None:
        result = _notate(KUROFUNE, KAEI_6, (KAEI_6,))

        assert result.issue_date.display_text == "嘉永六年"
        assert result.note == NOTE_LUNAR_DATE_UNKNOWN

    def test_資料の和暦の不一致と西暦の代替の理由をつなげて返す(self) -> None:
        result = _notate(
            _year(1912), WarekiDate("昭和", 1), (WarekiDate("明治", 45), WarekiDate("大正", 1))
        )

        assert result.issue_date.display_text == "西暦一九一二年"
        assert result.note == (
            "資料の和暦（昭和元年）が基準日（西暦1912年）の元号・年と一致しないため採用しなかった。"
            "元号が一意に決まらないため西暦で表記した"
        )

    def test_大宝より前は資料の和暦を使わない(self) -> None:
        result = _notate(_year(645), WarekiDate("大化", 1))

        assert result.issue_date.display_text == "西暦六四五年"
        assert result.note is None
