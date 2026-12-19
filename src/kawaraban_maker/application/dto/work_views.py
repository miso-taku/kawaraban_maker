"""作品・バージョンの表示内容（functional-design.md 8.4節）.

画像は識別子だけを持つ。URLの組み立ては表示（API）の関心事なので presentation で行う。
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.work import Work


@dataclass(frozen=True)
class VersionRefView:
    """バージョン一覧の1行."""

    number: int
    parent_number: int | None
    origin_kind: str
    saved_at: datetime

    @classmethod
    def of(cls, version: Version) -> "VersionRefView":
        return cls(
            number=version.number,
            parent_number=version.parent_number,
            origin_kind=version.origin.kind.value,
            saved_at=version.saved_at,
        )


@dataclass(frozen=True)
class WorkView:
    """作品とバージョン一覧."""

    work_id: UUID
    event_query: str
    medium: str
    created_at: datetime
    versions: tuple[VersionRefView, ...]

    @classmethod
    def of(cls, work: Work) -> "WorkView":
        return cls(
            work_id=work.id,
            event_query=work.event_query.text,
            medium=work.medium.value,
            created_at=work.created_at,
            versions=tuple(VersionRefView.of(version) for version in work.versions),
        )


@dataclass(frozen=True)
class VersionOriginView:
    kind: str
    changed_elements: tuple[str, ...]  # 値の昇順
    instruction: str | None


@dataclass(frozen=True)
class ArticleView:
    title: str
    headline: str | None
    body: str


@dataclass(frozen=True)
class IssueDateView:
    display_text: str
    precision: str


@dataclass(frozen=True)
class VersionImagesView:
    composite_id: UUID
    thumbnail_id: UUID
    background_id: UUID
    illustration_id: UUID | None


@dataclass(frozen=True)
class WorkVersionView:
    """バージョンの内容."""

    work_id: UUID
    number: int
    parent_number: int | None
    medium: str
    origin: VersionOriginView
    article: ArticleView
    publisher: str
    issue_date: IssueDateView
    images: VersionImagesView
    review_performed: bool
    saved_at: datetime
    versions: tuple[VersionRefView, ...]

    @classmethod
    def of(cls, work: Work, version: Version) -> "WorkVersionView":
        assets = version.assets
        illustration = assets.illustration
        return cls(
            work_id=work.id,
            number=version.number,
            parent_number=version.parent_number,
            medium=version.medium.value,
            origin=VersionOriginView(
                kind=version.origin.kind.value,
                changed_elements=tuple(sorted(e.value for e in version.origin.changed_elements)),
                instruction=version.origin.instruction,
            ),
            article=ArticleView(
                title=version.article.title,
                headline=version.article.headline,
                body=version.article.body,
            ),
            publisher=version.publisher.name,
            issue_date=IssueDateView(
                display_text=version.issue_date.display_text,
                precision=version.issue_date.date.precision.value,
            ),
            images=VersionImagesView(
                composite_id=assets.composite.asset_id,
                thumbnail_id=assets.thumbnail.asset_id,
                background_id=assets.background.asset_id,
                illustration_id=illustration.asset_id if illustration is not None else None,
            ),
            review_performed=version.review is not None,
            saved_at=version.saved_at,
            versions=tuple(VersionRefView.of(v) for v in work.versions),
        )
