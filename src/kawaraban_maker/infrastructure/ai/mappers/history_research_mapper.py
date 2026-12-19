"""歴史調査の出力 → HistoricalResearch（ドメインの値オブジェクト）への変換.

参考資料にできるのは検索結果（SearchHit）だけで、AIは資料を番号（s1, s2…）で選ぶ（FR-107）。
一覧にない番号は捨てる。受け入れの判定（特定不能・資料不足）はドメインの
`ResearchSufficiencyPolicy` に任せる。
"""

from collections.abc import Iterable
from datetime import datetime
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, UUID, uuid5

from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.historical_research import (
    HistoricalResearch,
    LaterDevelopment,
    ReportingPoint,
)
from kawaraban_maker.domain.models.work.source import Source
from kawaraban_maker.domain.services.research_sufficiency_policy import (
    ResearchSufficiencyPolicy,
)
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.schemas.history_researcher_output import (
    HistoryResearcherOutput,
    LaterDevelopmentOutput,
)
from kawaraban_maker.infrastructure.ai.web_search import SearchHit


class MalformedResearchOutputError(MalformedOutputError):
    """AIの出力が、ドメインの値として成り立たない（日付の不正・必須項目の欠落など）."""


def source_label(index: int) -> str:
    """検索結果の番号（0始まり）に対する、AIに見せる資料の番号（s1, s2…）."""
    return f"s{index + 1}"


def _source_uuid(hit: SearchHit) -> UUID:
    return uuid5(NAMESPACE_URL, hit.url)


def _verified_labels(ids: Iterable[str], hits: tuple[SearchHit, ...]) -> list[str]:
    known = {source_label(i) for i in range(len(hits))}
    chosen: list[str] = []
    for raw in ids:
        label = raw.strip().lower()
        if label in known and label not in chosen:
            chosen.append(label)
    return chosen


def _date(
    year: int | None, month: int | None, day: int | None, approximate: bool = False
) -> HistoricalDate | None:
    if year is None:
        return None
    if month is None:
        precision = DatePrecision.CIRCA_YEAR if approximate else DatePrecision.YEAR
        return HistoricalDate(year, precision)
    if day is None:
        return HistoricalDate(year, DatePrecision.MONTH, month)
    return HistoricalDate(year, DatePrecision.DAY, month, day)


def _wareki(output: HistoryResearcherOutput) -> WarekiDate | None:
    if not output.wareki_era or output.wareki_year is None:
        return None
    month = output.wareki_month
    return WarekiDate(
        output.wareki_era,
        output.wareki_year,
        month,
        output.wareki_day if month is not None else None,
        output.wareki_is_leap_month and month is not None,
    )


def _later(item: LaterDevelopmentOutput, uuids: dict[str, UUID]) -> LaterDevelopment | None:
    if not item.description.strip():
        return None
    try:
        occurred = _date(item.year, item.month, item.day)
    except ValueError:
        occurred = None  # 日付だけが不正な後世の情報は、日付なしで残す
    labels = (label.strip().lower() for label in item.source_ids)
    ids = tuple(dict.fromkeys(uuids[label] for label in labels if label in uuids))
    return LaterDevelopment(item.description.strip(), occurred, ids)


def _clean(texts: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(text.strip() for text in texts if text.strip()))


def map_research_output(
    output: HistoryResearcherOutput, hits: tuple[SearchHit, ...], retrieved_at: datetime
) -> HistoricalResearch:
    """AIの出力と検索結果から、歴史調査を作る.

    Raises:
        EventNotIdentifiedError: 出来事を特定できない（FR-010）。
        InsufficientSourcesError: 検索結果にある資料を1件も根拠にできていない（TBD-05）。
        MalformedResearchOutputError: 出力がドメインの値として成り立たない。
    """
    labels = _verified_labels(output.source_ids, hits)
    ResearchSufficiencyPolicy.ensure(output.identified, len(labels))
    by_label = {source_label(i): hit for i, hit in enumerate(hits)}
    sources = tuple(
        Source(
            source_id=_source_uuid(by_label[label]),
            title=by_label[label].title,
            origin=urlsplit(by_label[label].url).hostname or by_label[label].url,
            url=by_label[label].url,
            retrieved_at=retrieved_at,
            excerpt=by_label[label].excerpt,
        )
        for label in labels
    )
    uuids = {label: _source_uuid(by_label[label]) for label in labels}
    try:
        date = _date(
            output.reporting_year,
            output.reporting_month,
            output.reporting_day if output.reporting_month is not None else None,
            output.date_is_approximate,
        )
        if date is None:
            raise ValueError("代表日の年がありません")
        later = tuple(
            item for raw in output.later_developments if (item := _later(raw, uuids)) is not None
        )
        return HistoricalResearch(
            official_name=output.official_name.strip(),
            reporting_point=ReportingPoint(
                date, output.reporting_place.strip(), output.selection_reason.strip()
            ),
            location=output.location.strip(),
            summary=output.summary.strip(),
            background=output.background.strip(),
            uncertainties=_clean(output.uncertainties),
            sources=sources,
            claims=(),
            later_developments=later,
            wareki_hint=_wareki(output),
        )
    except ValueError as error:
        raise MalformedResearchOutputError(str(error)) from error
