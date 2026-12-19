"""作品一覧の表示内容."""

from dataclasses import dataclass

from kawaraban_maker.application.ports.work_query_service import WorkSummary


@dataclass(frozen=True)
class WorkListView:
    """作品一覧. 各行は読み取りモデルの `WorkSummary` をそのまま使う."""

    items: tuple[WorkSummary, ...]
