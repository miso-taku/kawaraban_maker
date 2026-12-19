"""永続化の値変換（codecs）のテスト."""

import json
from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest

from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.shared.review_result import Finding, QualityItem
from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.historical_research import LaterDevelopment
from kawaraban_maker.infrastructure.persistence import codecs
from tests.fakes.builders import FIXED_NOW, a_finding, a_review, a_settings

JST = timezone(timedelta(hours=9))


class TestDatetime:
    def test_UTCに正規化したISO8601文字列にする(self) -> None:
        local = datetime(2026, 12, 19, 21, 0, tzinfo=JST)

        assert codecs.encode_datetime(local) == "2026-12-19T12:00:00+00:00"

    def test_文字列から同じ時刻に戻せる(self) -> None:
        assert codecs.decode_datetime(codecs.encode_datetime(FIXED_NOW)) == FIXED_NOW

    def test_タイムゾーンのない日時は保存できない(self) -> None:
        with pytest.raises(ValueError, match="タイムゾーン"):
            codecs.encode_datetime(datetime(2026, 12, 19))

    def test_Noneはそのまま扱う(self) -> None:
        assert codecs.encode_optional_datetime(None) is None
        assert codecs.decode_optional_datetime(None) is None


@pytest.mark.parametrize(
    "date",
    [
        HistoricalDate(1853, DatePrecision.DAY, 7, 8),
        HistoricalDate(1600, DatePrecision.MONTH, 10),
        HistoricalDate(-2560, DatePrecision.CIRCA_YEAR),
    ],
)
def test_歴史上の日付を往復できる(date: HistoricalDate) -> None:
    assert codecs.decode_historical_date(codecs.encode_historical_date(date)) == date


@pytest.mark.parametrize(
    "hint",
    [None, WarekiDate("嘉永", 6, 6, 3), WarekiDate("天保", 3, 5, is_leap_month=True)],
)
def test_和暦の日付を往復できる(hint: WarekiDate | None) -> None:
    assert codecs.decode_wareki(codecs.encode_wareki(hint)) == hint


def test_後世の情報を往復できる() -> None:
    developments = (
        LaterDevelopment("日米和親条約", HistoricalDate(1854, DatePrecision.YEAR), (uuid4(),)),
        LaterDevelopment("開国が進む", None),
    )

    restored = codecs.decode_later_developments(codecs.encode_later_developments(developments))

    assert restored == developments


@pytest.mark.parametrize("instruction", [None, "江戸っ子らしく"])
def test_生成設定を往復できる(instruction: str | None) -> None:
    settings = a_settings(instruction=instruction)

    assert codecs.decode_settings(codecs.encode_settings(settings)) == settings


def test_JSONは日本語をエスケープしない() -> None:
    assert "黒船来航" in codecs.encode_settings(a_settings())


def test_考証結果を往復できる() -> None:
    review = a_review(
        failed=(QualityItem.QA11_FACTUAL_CONSISTENCY,),
        scores={QualityItem.QA15_MEDIUM_FIT: 70, QualityItem.QA18_APPEAL: 90},
        findings=(
            a_finding(QualityItem.QA11_FACTUAL_CONSISTENCY),
            Finding(QualityItem.QA18_APPEAL, None, "地味", fixable=False),
        ),
    )

    assert codecs.decode_review(*codecs.encode_review(review)) == review


@pytest.mark.parametrize(
    "reason",
    [FailureReason(JobStep.REVIEWING, "上限", retryable=True), FailureReason(None, "中断", False)],
)
def test_失敗理由を往復できる(reason: FailureReason) -> None:
    assert codecs.decode_failure(codecs.encode_failure(reason)) == reason


def test_失敗理由がなければNone() -> None:
    assert codecs.encode_failure(None) is None
    assert codecs.decode_failure(None) is None


def test_構成要素の集合は値の昇順のJSON配列にする() -> None:
    elements = frozenset({ElementKind.TITLE, ElementKind.BODY})

    encoded = codecs.encode_elements(elements)

    assert json.loads(encoded) == ["body", "title"]
    assert codecs.decode_elements(encoded) == elements


def test_工程の列は順序を保って往復できる() -> None:
    steps = (JobStep.WRITING, JobStep.RESEARCHING)

    assert codecs.decode_steps(codecs.encode_steps(steps)) == steps


def test_識別子の列と文字列の列を往復できる() -> None:
    ids = (uuid4(), uuid4())
    texts = ("日付に諸説あり", "場所は推定")

    assert codecs.decode_uuids(codecs.encode_uuids(ids)) == ids
    assert codecs.decode_strings(codecs.encode_strings(texts)) == texts


def test_UTC以外の時刻もUTCで保存される() -> None:
    assert codecs.encode_datetime(FIXED_NOW.astimezone(JST)).endswith("+00:00")
    assert codecs.decode_datetime("2026-12-19T12:00:00+00:00").tzinfo == UTC
