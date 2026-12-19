"""歴史調査・報道時点・後世の情報."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from uuid import UUID

from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.work.claim import Claim
from kawaraban_maker.domain.models.work.historical_date import HistoricalDate, WarekiDate
from kawaraban_maker.domain.models.work.source import Source


@dataclass(frozen=True)
class ReportingPoint:
    """報道時点. 記事に含められる情報の範囲を決める."""

    date: HistoricalDate  # 代表日
    place: str  # 報道地点（原則、出来事の発生地周辺）［仮採用: TBD-19］
    selection_reason: str  # 代表日を選んだ理由（FR-108）

    def __post_init__(self) -> None:
        if not self.place.strip() or not self.selection_reason.strip():
            raise ValueError("報道地点と代表日の選定理由は必須です")


@dataclass(frozen=True)
class LaterDevelopment:
    """後世の情報. 作品本体には含めず、歴史解説にだけ表示する（FR-506）."""

    description: str
    occurred: HistoricalDate | None
    source_ids: tuple[UUID, ...] = ()

    def __post_init__(self) -> None:
        if not self.description.strip():
            raise ValueError("後世の情報の説明は必須です")
        object.__setattr__(self, "source_ids", tuple(self.source_ids))


def _ensure_known(source_ids: Iterable[UUID], known: set[UUID]) -> None:
    if not set(source_ids) <= known:
        raise ValueError("存在しない参考資料を参照しています")


@dataclass(frozen=True)
class HistoricalResearch:
    """歴史調査. バージョンごとのスナップショットとして保持する（FR-405、FR-507）."""

    official_name: str  # 出来事の正式名称
    reporting_point: ReportingPoint  # 報道時点
    location: str  # 発生場所
    summary: str  # 概要
    background: str  # 時代背景
    uncertainties: tuple[str, ...]  # 日付・場所・史料の不確実性（FR-108）
    sources: tuple[Source, ...]  # 参考資料
    claims: tuple[Claim, ...]  # 記述の分類
    later_developments: tuple[LaterDevelopment, ...] = ()
    wareki_hint: WarekiDate | None = None  # 資料から得た和暦（旧暦の月日を含む）

    def __post_init__(self) -> None:
        if not (self.official_name.strip() and self.location.strip() and self.summary.strip()):
            raise ValueError("出来事の正式名称・発生場所・概要は必須です")
        for name in ("uncertainties", "sources", "claims", "later_developments"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        if not self.sources:
            raise ValueError("参考資料が1件もない調査結果は扱えません")  # TBD-05
        known = {source.source_id for source in self.sources}
        if len(known) != len(self.sources):
            raise ValueError("参考資料のIDが重複しています")
        for claim in self.claims:
            _ensure_known(claim.source_ids, known)
        for development in self.later_developments:
            _ensure_known(development.source_ids, known)

    def replace_claims(
        self, elements: frozenset[ElementKind], claims: tuple[Claim, ...]
    ) -> "HistoricalResearch":
        """指定した構成要素の記述をすべて claims に置き換え、ほかの記述は引き継ぐ."""
        kept = tuple(claim for claim in self.claims if claim.target not in elements)
        return replace(self, claims=kept + tuple(claims))
