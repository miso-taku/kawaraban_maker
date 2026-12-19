"""バージョン."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from kawaraban_maker.domain.exceptions import DomainError
from kawaraban_maker.domain.models.shared.generation_settings import GenerationSettings
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.shared.review_result import ReviewResult
from kawaraban_maker.domain.models.work.article import Article
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.domain.models.work.image_asset import ImageAssetSet
from kawaraban_maker.domain.models.work.issue_date import IssueDate
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind


@dataclass(frozen=True, eq=False)
class Version:
    """作品のある編集時点の状態. 保存後は変更しない（FR-304）.

    構築は作品（集約ルート）とリポジトリの復元だけが行う。不変条件はエンティティの
    ビジネスルールなので、違反は DomainError にする（値オブジェクトの入力検証は ValueError）。
    """

    version_id: UUID
    number: int  # 作品内で1から振る連番
    parent_number: int | None  # 元バージョンの番号（新規生成は None）
    draft: VersionDraft
    saved_at: datetime

    def __post_init__(self) -> None:
        if self.number < 1:
            raise DomainError("バージョン番号は1以上です")
        is_initial = self.origin.kind is VersionOriginKind.INITIAL
        if is_initial and (self.number != 1 or self.parent_number is not None):
            raise DomainError("新規生成のバージョンは番号1で、元バージョンを持ちません")
        if not is_initial and self.number == 1:
            raise DomainError("番号1のバージョンは新規生成の由来だけです")
        if not is_initial and self.parent_number is None:
            raise DomainError("新規生成以外のバージョンには元バージョンが必要です")
        if self.parent_number is not None and not 1 <= self.parent_number < self.number:
            raise DomainError("元バージョンの番号は自分の番号より小さくしてください")
        if self.draft.needs_rendering:
            raise DomainError("完成画像を組版し直していない下書きは保存できません")

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self.version_id == other.version_id

    def __hash__(self) -> int:
        return hash(self.version_id)

    @property
    def medium(self) -> Medium:
        return self.draft.medium

    @property
    def article(self) -> Article:
        return self.draft.article

    @property
    def publisher(self) -> Publisher:
        return self.draft.publisher

    @property
    def issue_date(self) -> IssueDate:
        return self.draft.issue_date

    @property
    def research(self) -> HistoricalResearch:
        return self.draft.research

    @property
    def assets(self) -> ImageAssetSet:
        return self.draft.assets

    @property
    def review(self) -> ReviewResult | None:
        return self.draft.review

    @property
    def settings(self) -> GenerationSettings:
        return self.draft.settings

    @property
    def origin(self) -> VersionOrigin:
        return self.draft.origin
