"""歴史調査・報道時点・後世の情報のテスト."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.historical_date import DatePrecision, HistoricalDate
from kawaraban_maker.domain.models.work.historical_research import (
    HistoricalResearch,
    LaterDevelopment,
    ReportingPoint,
)
from kawaraban_maker.domain.models.work.source import Source

DATE = HistoricalDate(1853, DatePrecision.DAY, 7, 8)
POINT = ReportingPoint(DATE, "浦賀", "来航した日")


def _source(source_id: UUID) -> Source:
    return Source(source_id, "資料", "取得元", None, datetime(2026, 1, 1, tzinfo=UTC), "抜粋")


def _research(
    sources: tuple[Source, ...],
    claims: tuple[Claim, ...] = (),
    later: tuple[LaterDevelopment, ...] = (),
) -> HistoricalResearch:
    return HistoricalResearch(
        official_name="黒船来航",
        reporting_point=POINT,
        location="浦賀",
        summary="概要",
        background="背景",
        uncertainties=(),
        sources=sources,
        claims=claims,
        later_developments=later,
    )


class TestReportingPoint:
    @pytest.mark.parametrize(("place", "reason"), [(" ", "理由"), ("浦賀", " ")])
    def test_報道地点か選定理由が空の場合ValueErrorになる(self, place: str, reason: str) -> None:
        with pytest.raises(ValueError, match="報道"):
            ReportingPoint(DATE, place, reason)


class TestLaterDevelopment:
    def test_説明が空の場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="後世の情報"):
            LaterDevelopment(" ", None)


class TestHistoricalResearch:
    def test_参考資料と記述を持つ調査結果を作れる(self) -> None:
        source_id = uuid4()
        claim = Claim("来航", ClaimKind.FACT, ElementKind.BODY, (source_id,))

        research = _research((_source(source_id),), (claim,))

        assert research.claims == (claim,)

    @pytest.mark.parametrize("field", ["official_name", "location", "summary"])
    def test_必須項目が空白のみの場合ValueErrorになる(self, field: str) -> None:
        research = _research((_source(uuid4()),))

        with pytest.raises(ValueError, match="必須"):
            replace(research, **{field: " "})

    def test_参考資料が1件もない場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="参考資料が1件もない"):
            _research(())

    def test_参考資料のIDが重複する場合ValueErrorになる(self) -> None:
        source_id = uuid4()

        with pytest.raises(ValueError, match="重複"):
            _research((_source(source_id), _source(source_id)))

    def test_存在しない参考資料を参照する記述の場合ValueErrorになる(self) -> None:
        claim = Claim("来航", ClaimKind.FACT, ElementKind.BODY, (uuid4(),))

        with pytest.raises(ValueError, match="存在しない参考資料"):
            _research((_source(uuid4()),), (claim,))

    def test_存在しない参考資料を参照する後世の情報の場合ValueErrorになる(self) -> None:
        later = LaterDevelopment("日米和親条約", None, (uuid4(),))

        with pytest.raises(ValueError, match="存在しない参考資料"):
            _research((_source(uuid4()),), later=(later,))

    def test_指定した構成要素の記述だけを差し替える(self) -> None:
        source_id = uuid4()
        title_claim = Claim("黒船", ClaimKind.FICTION, ElementKind.TITLE)
        body_claim = Claim("来航", ClaimKind.FACT, ElementKind.BODY, (source_id,))
        research = _research((_source(source_id),), (title_claim, body_claim))
        new_body_claim = Claim("新しい本文", ClaimKind.FICTION, ElementKind.BODY)

        replaced = research.replace_claims(frozenset({ElementKind.BODY}), (new_body_claim,))

        assert replaced.claims == (title_claim, new_body_claim)
        assert research.claims == (title_claim, body_claim)

    def test_差し替える記述も既知の参考資料だけを参照する(self) -> None:
        research = _research((_source(uuid4()),))
        unknown = Claim("来航", ClaimKind.FACT, ElementKind.BODY, (uuid4(),))

        with pytest.raises(ValueError, match="存在しない参考資料"):
            research.replace_claims(frozenset({ElementKind.BODY}), (unknown,))
