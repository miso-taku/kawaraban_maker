"""値オブジェクト ⇔ SQLiteの列値（文字列・JSON）の変換.

日時は UTC に正規化した ISO 8601 文字列（文字列の順序が時刻の順序になる）、列挙型は値、
JSON は日本語をそのまま・キー順固定で保存する。
"""

import json
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.generation_settings import GenerationSettings
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.shared.review_result import Finding, QualityItem, ReviewResult
from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.historical_research import LaterDevelopment


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


# 日時 -----------------------------------------------------------------------


def encode_datetime(value: datetime) -> str:
    """タイムゾーン付きの日時を UTC の ISO 8601 文字列にする.

    Raises:
        ValueError: タイムゾーンのない日時の場合（時刻の順序が決まらないため保存しない）.
    """
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("タイムゾーンのない日時は保存できません")
    return value.astimezone(UTC).isoformat()


def decode_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(UTC)


def encode_optional_datetime(value: datetime | None) -> str | None:
    return None if value is None else encode_datetime(value)


def decode_optional_datetime(value: str | None) -> datetime | None:
    return None if value is None else decode_datetime(value)


# 歴史上の日付・和暦・後世の情報 ------------------------------------------------


def encode_historical_date(date: HistoricalDate) -> dict[str, Any]:
    return {
        "year": date.year,
        "month": date.month,
        "day": date.day,
        "precision": date.precision.value,
    }


def decode_historical_date(value: dict[str, Any]) -> HistoricalDate:
    return HistoricalDate(
        year=value["year"],
        precision=DatePrecision(value["precision"]),
        month=value["month"],
        day=value["day"],
    )


def encode_wareki(hint: WarekiDate | None) -> str | None:
    if hint is None:
        return None
    return dumps(
        {
            "era_name": hint.era_name,
            "era_year": hint.era_year,
            "month": hint.month,
            "day": hint.day,
            "is_leap_month": hint.is_leap_month,
        }
    )


def decode_wareki(value: str | None) -> WarekiDate | None:
    if value is None:
        return None
    return WarekiDate(**json.loads(value))


def encode_later_developments(developments: Iterable[LaterDevelopment]) -> str:
    return dumps(
        [
            {
                "description": d.description,
                "occurred": None if d.occurred is None else encode_historical_date(d.occurred),
                "source_ids": [str(source_id) for source_id in d.source_ids],
            }
            for d in developments
        ]
    )


def decode_later_developments(value: str) -> tuple[LaterDevelopment, ...]:
    return tuple(
        LaterDevelopment(
            description=item["description"],
            occurred=None if item["occurred"] is None else decode_historical_date(item["occurred"]),
            source_ids=tuple(UUID(source_id) for source_id in item["source_ids"]),
        )
        for item in json.loads(value)
    )


# 生成設定・考証結果・失敗理由 --------------------------------------------------


def encode_settings(settings: GenerationSettings) -> str:
    return dumps(
        {
            "event_query": settings.event_query.text,
            "medium": settings.medium.value,
            "publisher": settings.publisher.name,
            "additional_instruction": settings.additional_instruction,
            "model_names": dict(settings.model_names),
            "prompt_versions": dict(settings.prompt_versions),
        }
    )


def decode_settings(value: str) -> GenerationSettings:
    data = json.loads(value)
    return GenerationSettings(
        event_query=EventQuery(data["event_query"]),
        medium=Medium(data["medium"]),
        publisher=Publisher(data["publisher"]),
        additional_instruction=data["additional_instruction"],
        model_names=data["model_names"],
        prompt_versions=data["prompt_versions"],
    )


def encode_review(review: ReviewResult) -> tuple[str, str, str, str]:
    """考証結果を reviews の (mandatory, scores, findings, reviewed_at) にする."""
    findings = [
        {
            "item": f.item.value,
            "target": None if f.target is None else f.target.value,
            "description": f.description,
            "fixable": f.fixable,
        }
        for f in review.findings
    ]
    return (
        dumps({item.value: passed for item, passed in review.mandatory_passed.items()}),
        dumps({item.value: score for item, score in review.scores.items()}),
        dumps(findings),
        encode_datetime(review.reviewed_at),
    )


def decode_review(mandatory: str, scores: str, findings: str, reviewed_at: str) -> ReviewResult:
    return ReviewResult(
        mandatory_passed={QualityItem(k): v for k, v in json.loads(mandatory).items()},
        scores={QualityItem(k): v for k, v in json.loads(scores).items()},
        findings=tuple(
            Finding(
                item=QualityItem(f["item"]),
                target=None if f["target"] is None else ElementKind(f["target"]),
                description=f["description"],
                fixable=f["fixable"],
            )
            for f in json.loads(findings)
        ),
        reviewed_at=decode_datetime(reviewed_at),
    )


def encode_failure(reason: FailureReason | None) -> str | None:
    if reason is None:
        return None
    step = None if reason.step is None else reason.step.value
    return dumps({"step": step, "message": reason.message, "retryable": reason.retryable})


def decode_failure(value: str | None) -> FailureReason | None:
    if value is None:
        return None
    data = json.loads(value)
    step = None if data["step"] is None else JobStep(data["step"])
    return FailureReason(step, data["message"], data["retryable"])


# 列挙型・識別子・文字列の列 ---------------------------------------------------


def encode_elements(elements: Iterable[ElementKind]) -> str:
    return dumps(sorted(element.value for element in elements))


def decode_elements(value: str) -> frozenset[ElementKind]:
    return frozenset(ElementKind(element) for element in json.loads(value))


def encode_steps(steps: Iterable[JobStep]) -> str:
    return dumps([step.value for step in steps])


def decode_steps(value: str) -> tuple[JobStep, ...]:
    return tuple(JobStep(step) for step in json.loads(value))


def encode_uuids(ids: Iterable[UUID]) -> str:
    return dumps([str(value) for value in ids])


def decode_uuids(value: str) -> tuple[UUID, ...]:
    return tuple(UUID(item) for item in json.loads(value))


def encode_strings(texts: Iterable[str]) -> str:
    return dumps(list(texts))


def decode_strings(value: str) -> tuple[str, ...]:
    return tuple(json.loads(value))
