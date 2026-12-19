"""歴史調査の出力 → HistoricalResearch の変換のテスト."""

from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

import pytest

from kawaraban_maker.domain.exceptions import EventNotIdentifiedError, InsufficientSourcesError
from kawaraban_maker.domain.models.work.historical_date import DatePrecision
from kawaraban_maker.infrastructure.ai.mappers.history_research_mapper import (
    MalformedResearchOutputError,
    map_research_output,
    source_label,
)
from kawaraban_maker.infrastructure.ai.schemas.history_researcher_output import (
    HistoryResearcherOutput,
    LaterDevelopmentOutput,
)
from kawaraban_maker.infrastructure.ai.web_search import SearchHit

NOW = datetime(2026, 12, 20, 9, 0, tzinfo=UTC)
HIT_A = SearchHit("https://example.com/perry", "ペリー来航", "米国艦隊が浦賀沖に来航した")
HIT_B = SearchHit("https://www.example.org/edo/kurofune", "黒船とは", "四隻の艦隊であった")


def an_output(**overrides: object) -> HistoryResearcherOutput:
    values: dict[str, object] = {
        "identified": True,
        "official_name": "黒船来航",
        "location": "相模国浦賀沖",
        "summary": "米国の艦隊が浦賀沖に来航し、開国を求めた",
        "background": "鎖国のもと異国船への警戒が強まっていた",
        "reporting_year": 1853,
        "reporting_month": 7,
        "reporting_day": 8,
        "reporting_place": "浦賀",
        "selection_reason": "艦隊が最初に来航した日",
        "source_ids": ["s1"],
    }
    values.update(overrides)
    return HistoryResearcherOutput.model_validate(values)


def _map(output: HistoryResearcherOutput, hits: tuple[SearchHit, ...] = (HIT_A, HIT_B)):  # type: ignore[no-untyped-def]
    return map_research_output(output, hits, NOW)


def test_資料の番号は1から始まるs番号() -> None:
    assert [source_label(i) for i in range(3)] == ["s1", "s2", "s3"]


class TestSources:
    def test_選んだ資料だけを検索結果から参考資料にする(self) -> None:
        research = _map(an_output(source_ids=["s2"]))

        assert len(research.sources) == 1
        source = research.sources[0]
        assert source.title == HIT_B.title
        assert source.url == HIT_B.url
        assert source.excerpt == HIT_B.excerpt
        assert source.origin == "www.example.org"
        assert source.retrieved_at == NOW
        assert source.source_id == uuid5(NAMESPACE_URL, HIT_B.url)

    def test_存在しない資料IDは捨てる(self) -> None:
        research = _map(an_output(source_ids=["s1", "s9", "https://evil.example/x"]))

        assert [s.url for s in research.sources] == [HIT_A.url]

    def test_重複した資料IDは1件にする(self) -> None:
        research = _map(an_output(source_ids=["s1", "s1", " S1 "]))

        assert len(research.sources) == 1

    def test_選んだ順に並べる(self) -> None:
        research = _map(an_output(source_ids=["s2", "s1"]))

        assert [s.url for s in research.sources] == [HIT_B.url, HIT_A.url]

    def test_記述の分類は空で返す(self) -> None:
        assert _map(an_output()).claims == ()


class TestJudgement:
    def test_特定できなければ特定不能になる(self) -> None:
        with pytest.raises(EventNotIdentifiedError):
            _map(an_output(identified=False))

    def test_特定できても有効な資料がなければ資料不足になる(self) -> None:
        with pytest.raises(InsufficientSourcesError):
            _map(an_output(source_ids=["s9"]))

    def test_検索結果が0件なら資料不足になる(self) -> None:
        with pytest.raises(InsufficientSourcesError):
            _map(an_output(source_ids=["s1"]), hits=())

    def test_特定不能の出力は他の項目が空でもよい(self) -> None:
        output = HistoryResearcherOutput.model_validate({"identified": False})

        with pytest.raises(EventNotIdentifiedError):
            _map(output)


class TestReportingPoint:
    def test_年月日が分かれば日の精度になる(self) -> None:
        point = _map(an_output()).reporting_point

        assert (point.date.year, point.date.month, point.date.day) == (1853, 7, 8)
        assert point.date.precision is DatePrecision.DAY
        assert point.place == "浦賀"
        assert point.selection_reason == "艦隊が最初に来航した日"

    def test_日がなければ月の精度になる(self) -> None:
        date = _map(an_output(reporting_day=None)).reporting_point.date

        assert (date.precision, date.month, date.day) == (DatePrecision.MONTH, 7, None)

    def test_月がなければ年の精度になり日は捨てる(self) -> None:
        date = _map(an_output(reporting_month=None)).reporting_point.date

        assert (date.precision, date.month, date.day) == (DatePrecision.YEAR, None, None)

    def test_おおよその年は頃の精度になる(self) -> None:
        date = _map(
            an_output(reporting_month=None, reporting_day=None, date_is_approximate=True)
        ).reporting_point.date

        assert date.precision is DatePrecision.CIRCA_YEAR

    def test_紀元前の年を扱える(self) -> None:
        date = _map(
            an_output(reporting_year=-2560, reporting_month=None, reporting_day=None)
        ).reporting_point.date

        assert date.year == -2560

    @pytest.mark.parametrize(
        "overrides",
        [
            {"reporting_year": None},
            {"reporting_year": 0},
            {"reporting_month": 2, "reporting_day": 30},
            {"reporting_month": 13},
            {"reporting_place": " "},
            {"selection_reason": ""},
        ],
    )
    def test_代表日や報道地点が不正なら形式不正になる(self, overrides: dict[str, object]) -> None:
        with pytest.raises(MalformedResearchOutputError):
            _map(an_output(**overrides))


class TestOtherFields:
    def test_基本の項目を引き継ぐ(self) -> None:
        research = _map(an_output())

        assert research.official_name == "黒船来航"
        assert research.location == "相模国浦賀沖"
        assert research.summary.startswith("米国の艦隊")
        assert research.background.startswith("鎖国")

    @pytest.mark.parametrize("field", ["official_name", "location", "summary"])
    def test_必須の項目が空なら形式不正になる(self, field: str) -> None:
        with pytest.raises(MalformedResearchOutputError):
            _map(an_output(**{field: " "}))

    def test_不確実性は空白を除き重複をまとめる(self) -> None:
        research = _map(
            an_output(uncertainties=[" 日付に諸説ある ", "", "日付に諸説ある", "場所は推定"])
        )

        assert research.uncertainties == ("日付に諸説ある", "場所は推定")

    def test_和暦が分かれば和暦のヒントにする(self) -> None:
        research = _map(an_output(wareki_era="嘉永", wareki_year=6, wareki_month=6, wareki_day=3))

        hint = research.wareki_hint
        assert hint is not None
        assert (hint.era_name, hint.era_year, hint.month, hint.day) == ("嘉永", 6, 6, 3)
        assert hint.is_leap_month is False

    def test_閏月の和暦を扱える(self) -> None:
        hint = _map(
            an_output(wareki_era="嘉永", wareki_year=6, wareki_month=6, wareki_is_leap_month=True)
        ).wareki_hint

        assert hint is not None
        assert hint.is_leap_month is True

    def test_和暦がなければヒントはなし(self) -> None:
        assert _map(an_output()).wareki_hint is None

    def test_元号だけで年がなければヒントはなし(self) -> None:
        assert _map(an_output(wareki_era="嘉永")).wareki_hint is None

    def test_不正な和暦は形式不正になる(self) -> None:
        with pytest.raises(MalformedResearchOutputError):
            _map(an_output(wareki_era="嘉永", wareki_year=0))


class TestLaterDevelopments:
    def test_後世の情報を引き継ぎ根拠の資料を対応付ける(self) -> None:
        later = LaterDevelopmentOutput(
            description="翌年に日米和親条約が結ばれた",
            year=1854,
            month=3,
            day=31,
            source_ids=["s1", "s9"],
        )

        research = _map(an_output(later_developments=[later]))

        development = research.later_developments[0]
        assert development.description == "翌年に日米和親条約が結ばれた"
        assert development.occurred is not None
        assert development.occurred.precision is DatePrecision.DAY
        assert development.source_ids == (uuid5(NAMESPACE_URL, HIT_A.url),)

    def test_日付のない後世の情報も扱える(self) -> None:
        later = LaterDevelopmentOutput(description="のちに歴史的な転換点とされた")

        development = _map(an_output(later_developments=[later])).later_developments[0]

        assert development.occurred is None
        assert development.source_ids == ()

    def test_説明が空の後世の情報は捨てる(self) -> None:
        later = LaterDevelopmentOutput(description="  ")

        assert _map(an_output(later_developments=[later])).later_developments == ()

    def test_不正な日付の後世の情報は日付なしにする(self) -> None:
        later = LaterDevelopmentOutput(description="その後", year=1854, month=2, day=30)

        development = _map(an_output(later_developments=[later])).later_developments[0]

        assert development.occurred is None


def test_取得元はホスト名だけにする() -> None:
    research = _map(an_output(source_ids=["s2"]))

    assert research.sources[0].origin == "www.example.org"
