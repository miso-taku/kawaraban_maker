"""UC-07 作品一覧を取得する."""

from kawaraban_maker.application.dto.work_list_view import WorkListView
from kawaraban_maker.application.ports.work_query_service import WorkQueryService


class ListWorks:
    """作品を、作品集約を組み立てずに新しい順で返す（FR-407）."""

    def __init__(self, queries: WorkQueryService) -> None:
        self._queries = queries

    def execute(self, limit: int, offset: int) -> WorkListView:
        """Raises: ValueError: limit が1未満、または offset が負の場合."""
        summaries = self._queries.list_summaries(newest_first=True, limit=limit, offset=offset)
        return WorkListView(tuple(summaries))
