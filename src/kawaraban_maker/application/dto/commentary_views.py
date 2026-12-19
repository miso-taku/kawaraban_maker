"""歴史解説の表示内容（functional-design.md 8.5節）."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from kawaraban_maker.domain.models.shared.review_result import ReviewResult
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.services.historical_date_notation import (
    to_western_text,
    to_western_text_with_wareki,
)

DISCLAIMER = "この作品は史実に基づいてAIが創作したものです。実在の史料ではありません。"


@dataclass(frozen=True)
class ReportingPointView:
    date_text: str  # 西暦. 資料から得た和暦があれば併記する
    place: str
    selection_reason: str


@dataclass(frozen=True)
class ClaimView:
    text: str
    kind: str  # fact / inference / fiction
    target: str
    source_ids: tuple[UUID, ...]
    note: str


@dataclass(frozen=True)
class SourceView:
    source_id: UUID
    title: str
    origin: str
    url: str | None
    retrieved_at: datetime
    excerpt: str


@dataclass(frozen=True)
class LaterDevelopmentView:
    description: str
    date_text: str | None
    source_ids: tuple[UUID, ...]


@dataclass(frozen=True)
class ReviewSummaryView:
    performed: bool
    mandatory_passed: dict[str, bool]  # 品質評価項目の識別子（QA-11 など）→ 合否
    scores: dict[str, int]

    @classmethod
    def of(cls, review: ReviewResult | None) -> "ReviewSummaryView":
        """考証結果から作る. 考証をしていなければ空にする."""
        if review is None:
            return cls(performed=False, mandatory_passed={}, scores={})
        return cls(
            performed=True,
            mandatory_passed=dict(sorted((i.value, p) for i, p in review.mandatory_passed.items())),
            scores=dict(sorted((i.value, s) for i, s in review.scores.items())),
        )


@dataclass(frozen=True)
class CommentaryView:
    """バージョンの歴史解説（FR-502〜FR-507）."""

    official_name: str
    location: str
    summary: str
    background: str
    reporting_point: ReportingPointView
    uncertainties: tuple[str, ...]
    claims: tuple[ClaimView, ...]
    sources: tuple[SourceView, ...]
    later_developments: tuple[LaterDevelopmentView, ...]
    review: ReviewSummaryView
    disclaimer: str

    @classmethod
    def of(cls, version: Version) -> "CommentaryView":
        research = version.research
        point = research.reporting_point
        review = version.review
        return cls(
            official_name=research.official_name,
            location=research.location,
            summary=research.summary,
            background=research.background,
            reporting_point=ReportingPointView(
                date_text=to_western_text_with_wareki(point.date, research.wareki_hint),
                place=point.place,
                selection_reason=point.selection_reason,
            ),
            uncertainties=research.uncertainties,
            claims=tuple(
                ClaimView(c.text, c.kind.value, c.target.value, c.source_ids, c.note)
                for c in research.claims
            ),
            sources=tuple(
                SourceView(s.source_id, s.title, s.origin, s.url, s.retrieved_at, s.excerpt)
                for s in research.sources
            ),
            later_developments=tuple(
                LaterDevelopmentView(
                    d.description,
                    to_western_text(d.occurred) if d.occurred is not None else None,
                    d.source_ids,
                )
                for d in research.later_developments
            ),
            review=ReviewSummaryView.of(review),
            disclaimer=DISCLAIMER,
        )
