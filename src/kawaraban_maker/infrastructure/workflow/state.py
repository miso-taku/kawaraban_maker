"""生成ワークフローの状態と依存."""

from dataclasses import dataclass
from enum import Enum

from kawaraban_maker.application.ports.editor_in_chief import EditorInChief
from kawaraban_maker.application.ports.historical_reviewer import HistoricalReviewer
from kawaraban_maker.application.ports.history_researcher import HistoryResearcher
from kawaraban_maker.application.ports.illustrator import Illustrator
from kawaraban_maker.application.ports.reporter import Reporter, WrittenArticle
from kawaraban_maker.application.ports.typesetter import Typesetter
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.shared.review_result import ReviewResult
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.domain.models.work.image_asset import ImageAsset
from kawaraban_maker.domain.models.work.issue_date import IssueDate
from kawaraban_maker.domain.repositories.asset_store import AssetStore
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from kawaraban_maker.domain.repositories.work_repository import WorkRepository
from kawaraban_maker.domain.services.issue_date_notation import IssueDateNotation


@dataclass(frozen=True)
class WorkflowDeps:
    """ワークフローが使うエージェント・組版・保存先と、設定値."""

    history_researcher: HistoryResearcher
    editor_in_chief: EditorInChief
    reporter: Reporter
    illustrator: Illustrator
    historical_reviewer: HistoricalReviewer
    typesetter: Typesetter
    assets: AssetStore
    jobs: GenerationJobRepository
    works: WorkRepository
    issue_date_notation: IssueDateNotation
    score_threshold: int
    max_revisions: int


class RevisionReason(Enum):
    """直前の自動修正の理由. 上限に達したときの失敗理由の文言を選ぶのに使う."""

    REVIEW = "review"  # 歴史考証の指摘
    SHORTEN = "shorten"  # 組版で枠に収まらない


@dataclass
class GenerationState:
    """1回の生成で工程をまたいで受け渡す途中の成果物."""

    job: GenerationJob
    research: HistoricalResearch | None = None
    issue_date: IssueDate | None = None
    plan: EditorialPlan | None = None
    written: WrittenArticle | None = None
    background: ImageAsset | None = None
    illustration: ImageAsset | None = None
    illustration_png: bytes | None = None
    review: ReviewResult | None = None
    last_revision_reason: RevisionReason | None = None

    def require_research(self) -> HistoricalResearch:
        return _require(self.research, "歴史調査")

    def require_issue_date(self) -> IssueDate:
        return _require(self.issue_date, "発行日")

    def require_plan(self) -> EditorialPlan:
        return _require(self.plan, "編集方針")

    def require_written(self) -> WrittenArticle:
        return _require(self.written, "記事")

    def require_background(self) -> ImageAsset:
        return _require(self.background, "背景")


def _require[T](value: T | None, name: str) -> T:
    if value is None:
        raise RuntimeError(f"ワークフローの順序の誤り: {name}がまだありません")
    return value
