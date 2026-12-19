"""作品閲覧APIのレスポンス（functional-design.md 8.4〜8.5節）.

画像のURLは、ここで識別子から組み立てる。
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from kawaraban_maker.application.dto.commentary_views import CommentaryView
from kawaraban_maker.application.dto.work_list_view import WorkListView
from kawaraban_maker.application.dto.work_views import (
    VersionRefView,
    WorkVersionView,
    WorkView,
)


def asset_url(asset_id: UUID) -> str:
    return f"/api/assets/{asset_id}"


def finished_image_url(work_id: UUID, number: int) -> str:
    return f"/api/works/{work_id}/versions/{number}/image.png"


class WorkSummaryResponse(BaseModel):
    work_id: UUID
    event_query: str
    official_name: str
    medium: str
    issue_date_text: str
    latest_version_number: int
    thumbnail_url: str
    created_at: datetime


class WorkListResponse(BaseModel):
    items: list[WorkSummaryResponse]

    @classmethod
    def of(cls, view: WorkListView) -> "WorkListResponse":
        return cls(
            items=[
                WorkSummaryResponse(
                    work_id=s.work_id,
                    event_query=s.event_query,
                    official_name=s.official_name,
                    medium=s.medium.value,
                    issue_date_text=s.issue_date_text,
                    latest_version_number=s.latest_version_number,
                    thumbnail_url=asset_url(s.thumbnail_asset_id),
                    created_at=s.created_at,
                )
                for s in view.items
            ]
        )


class VersionRefResponse(BaseModel):
    number: int
    parent_number: int | None
    origin_kind: str
    saved_at: datetime

    @classmethod
    def of(cls, view: VersionRefView) -> "VersionRefResponse":
        return cls(
            number=view.number,
            parent_number=view.parent_number,
            origin_kind=view.origin_kind,
            saved_at=view.saved_at,
        )


class WorkResponse(BaseModel):
    work_id: UUID
    event_query: str
    medium: str
    created_at: datetime
    versions: list[VersionRefResponse]

    @classmethod
    def of(cls, view: WorkView) -> "WorkResponse":
        return cls(
            work_id=view.work_id,
            event_query=view.event_query,
            medium=view.medium,
            created_at=view.created_at,
            versions=[VersionRefResponse.of(v) for v in view.versions],
        )


class OriginResponse(BaseModel):
    kind: str
    changed_elements: list[str]
    instruction: str | None


class ArticleResponse(BaseModel):
    title: str
    headline: str | None
    body: str


class IssueDateResponse(BaseModel):
    display_text: str
    precision: str


class ImagesResponse(BaseModel):
    finished_url: str
    thumbnail_url: str
    background_url: str
    illustration_url: str | None


class EditBody(BaseModel):
    """手動編集の入力. 変更する項目だけを送る. 値の検証はユースケースが行う."""

    title: str | None = None
    headline: str | None = None
    body: str | None = None
    publisher: str | None = None
    issue_date_text: str | None = None


class WorkVersionResponse(BaseModel):
    work_id: UUID
    number: int
    parent_number: int | None
    medium: str
    origin: OriginResponse
    article: ArticleResponse
    publisher: str
    issue_date: IssueDateResponse
    images: ImagesResponse
    review_performed: bool
    saved_at: datetime
    versions: list[VersionRefResponse]

    @classmethod
    def of(cls, view: WorkVersionView) -> "WorkVersionResponse":
        images = view.images
        return cls(
            work_id=view.work_id,
            number=view.number,
            parent_number=view.parent_number,
            medium=view.medium,
            origin=OriginResponse(
                kind=view.origin.kind,
                changed_elements=list(view.origin.changed_elements),
                instruction=view.origin.instruction,
            ),
            article=ArticleResponse(
                title=view.article.title, headline=view.article.headline, body=view.article.body
            ),
            publisher=view.publisher,
            issue_date=IssueDateResponse(
                display_text=view.issue_date.display_text, precision=view.issue_date.precision
            ),
            images=ImagesResponse(
                finished_url=finished_image_url(view.work_id, view.number),
                thumbnail_url=asset_url(images.thumbnail_id),
                background_url=asset_url(images.background_id),
                illustration_url=(
                    asset_url(images.illustration_id)
                    if images.illustration_id is not None
                    else None
                ),
            ),
            review_performed=view.review_performed,
            saved_at=view.saved_at,
            versions=[VersionRefResponse.of(v) for v in view.versions],
        )


class ReportingPointResponse(BaseModel):
    date_text: str
    place: str
    selection_reason: str


class ClaimResponse(BaseModel):
    text: str
    kind: str
    target: str
    sources: list[UUID]
    note: str


class SourceResponse(BaseModel):
    id: UUID
    title: str
    origin: str
    url: str | None
    retrieved_at: datetime
    excerpt: str


class LaterDevelopmentResponse(BaseModel):
    description: str
    date_text: str | None
    sources: list[UUID]


class ReviewResponse(BaseModel):
    performed: bool
    mandatory_passed: dict[str, bool]
    scores: dict[str, int]


class CommentaryResponse(BaseModel):
    official_name: str
    location: str
    summary: str
    background: str
    reporting_point: ReportingPointResponse
    uncertainties: list[str]
    claims: list[ClaimResponse]
    sources: list[SourceResponse]
    later_developments: list[LaterDevelopmentResponse]
    review: ReviewResponse
    disclaimer: str

    @classmethod
    def of(cls, view: CommentaryView) -> "CommentaryResponse":
        point = view.reporting_point
        return cls(
            official_name=view.official_name,
            location=view.location,
            summary=view.summary,
            background=view.background,
            reporting_point=ReportingPointResponse(
                date_text=point.date_text,
                place=point.place,
                selection_reason=point.selection_reason,
            ),
            uncertainties=list(view.uncertainties),
            claims=[
                ClaimResponse(
                    text=c.text,
                    kind=c.kind,
                    target=c.target,
                    sources=list(c.source_ids),
                    note=c.note,
                )
                for c in view.claims
            ],
            sources=[
                SourceResponse(
                    id=s.source_id,
                    title=s.title,
                    origin=s.origin,
                    url=s.url,
                    retrieved_at=s.retrieved_at,
                    excerpt=s.excerpt,
                )
                for s in view.sources
            ],
            later_developments=[
                LaterDevelopmentResponse(
                    description=d.description, date_text=d.date_text, sources=list(d.source_ids)
                )
                for d in view.later_developments
            ],
            review=ReviewResponse(
                performed=view.review.performed,
                mandatory_passed=view.review.mandatory_passed,
                scores=view.review.scores,
            ),
            disclaimer=view.disclaimer,
        )
