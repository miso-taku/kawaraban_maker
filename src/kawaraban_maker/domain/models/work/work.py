"""作品（集約ルート）."""

from collections.abc import Iterable
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from kawaraban_maker.domain.exceptions import DomainError, VersionNotFoundError
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind


def _ensure_storable(draft: VersionDraft, event_query: EventQuery) -> None:
    if draft.needs_rendering:
        raise DomainError("完成画像を組版し直していない下書きは保存できません")
    if draft.settings.event_query != event_query:
        raise DomainError("出来事名が下書きの生成設定と一致しません")


def _validate_versions(event_query: EventQuery, medium: Medium, versions: list[Version]) -> None:
    """作品のバージョン列の不変条件を検証する（元バージョンの存在は連番と Version の検証で保証）."""
    if not versions:
        raise DomainError("作品にはバージョンが1件以上必要です")
    if [version.number for version in versions] != list(range(1, len(versions) + 1)):
        raise DomainError("バージョン番号は1からの連番にしてください")
    if len({version.version_id for version in versions}) != len(versions):
        raise DomainError("バージョンの識別子が重複しています")
    for version in versions:
        if version.medium is not medium:
            raise DomainError("作品と異なる媒体のバージョンがあります")
        if version.settings.event_query != event_query:
            raise DomainError("出来事名が作品と異なるバージョンがあります")


class Work:
    """作品. ある出来事から作った瓦版・立て札と、その全バージョンを束ねる集約ルート."""

    _id: UUID
    _event_query: EventQuery
    _medium: Medium
    _created_at: datetime
    _versions: list[Version]

    def __init__(
        self,
        work_id: UUID,
        event_query: EventQuery,
        medium: Medium,
        created_at: datetime,
        versions: Iterable[Version],
    ) -> None:
        ordered = sorted(versions, key=lambda version: version.number)
        _validate_versions(event_query, medium, ordered)
        object.__setattr__(self, "_id", work_id)
        object.__setattr__(self, "_event_query", event_query)
        object.__setattr__(self, "_medium", medium)
        object.__setattr__(self, "_created_at", created_at)
        object.__setattr__(self, "_versions", ordered)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("作品の属性は変更できません")

    @classmethod
    def reconstruct(
        cls,
        work_id: UUID,
        event_query: EventQuery,
        medium: Medium,
        created_at: datetime,
        versions: Iterable[Version],
    ) -> "Work":
        """保存済みの作品とバージョンから集約を組み立て直す（コンストラクタと同じ検証）."""
        return cls(work_id, event_query, medium, created_at, versions)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Work):
            return NotImplemented
        return self._id == other._id

    def __hash__(self) -> int:
        return hash(self._id)

    @classmethod
    def create_from_first_version(
        cls,
        event_query: EventQuery,
        draft: VersionDraft,
        now: datetime,
        work_id: UUID | None = None,
        version_id: UUID | None = None,
    ) -> "Work":
        """初回バージョン（番号1、元バージョンなし）とともに作品を作る（FR-401）.

        Args:
            event_query: 出来事名.
            draft: 組版済みの新規生成の下書き.
            now: 作成日時（初回バージョンの保存日時にもなる）.
            work_id: 作品の識別子. 省略時は新しく振る.
            version_id: 初回バージョンの識別子. 省略時は新しく振る.

        Raises:
            DomainError: 由来が新規生成でない、要組版、出来事名が下書きの設定と異なる場合.
        """
        if draft.origin.kind is not VersionOriginKind.INITIAL:
            raise DomainError("作品は新規生成の下書きから作ります")
        _ensure_storable(draft, event_query)
        first = Version(version_id or uuid4(), 1, None, draft, now)
        return cls(work_id or uuid4(), event_query, draft.medium, now, [first])

    @property
    def id(self) -> UUID:
        return self._id

    @property
    def event_query(self) -> EventQuery:
        return self._event_query

    @property
    def medium(self) -> Medium:
        return self._medium

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def versions(self) -> tuple[Version, ...]:
        return tuple(self._versions)

    @property
    def latest_version(self) -> Version:
        return self._versions[-1]

    def version(self, number: int) -> Version:
        """指定した番号のバージョンを返す."""
        if not 1 <= number <= len(self._versions):
            raise VersionNotFoundError(f"バージョン {number} はありません")
        return self._versions[number - 1]

    def version_by_id(self, version_id: UUID) -> Version:
        """バージョンIDで取得する.

        Raises:
            VersionNotFoundError: 該当するバージョンがない場合.
        """
        for version in self._versions:
            if version.version_id == version_id:
                return version
        raise VersionNotFoundError("指定されたバージョンはありません")

    def add_version(
        self,
        base_number: int,
        draft: VersionDraft,
        now: datetime,
        version_id: UUID | None = None,
    ) -> Version:
        """元バージョンから作った下書きを、最新番号+1の新しいバージョンとして追加する.

        検証がすべて通った後にだけ追加するため、失敗しても作品の状態は変わらない。

        Args:
            base_number: 元バージョンの番号.
            draft: 組版済みの下書き.
            now: 保存日時.
            version_id: 新しいバージョンの識別子. 省略時は新しく振る.

        Returns:
            追加したバージョン.

        Raises:
            VersionNotFoundError: 元バージョンが存在しない場合.
            DomainError: 由来が新規生成、媒体・出来事名が作品と異なる、要組版、
                識別子が重複する場合.
        """
        self.version(base_number)  # 元バージョンの存在確認
        if draft.origin.kind is VersionOriginKind.INITIAL:
            raise DomainError("新規生成の下書きは既存の作品に追加できません")
        if draft.medium is not self._medium:
            raise DomainError("作品と異なる媒体の下書きは追加できません")
        _ensure_storable(draft, self._event_query)
        new_id = version_id or uuid4()
        if any(version.version_id == new_id for version in self._versions):
            raise DomainError("バージョンの識別子が重複しています")
        added = Version(new_id, len(self._versions) + 1, base_number, draft, now)
        self._versions.append(added)
        return added
