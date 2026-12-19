"""テスト用の作品一覧の読み取りモデル（インメモリ）."""

from kawaraban_maker.application.ports.work_query_service import (
    DEFAULT_LIMIT,
    WorkQueryService,
    WorkSummary,
)
from kawaraban_maker.domain.models.shared.medium import Medium


class InMemoryWorkQueryService(WorkQueryService):
    def __init__(self, summaries: list[WorkSummary] | None = None) -> None:
        # 渡されたリストを共有する（テストが後から作品を追加できるように）
        self._summaries = summaries if summaries is not None else []

    def list_summaries(
        self,
        keyword: str | None = None,
        medium: Medium | None = None,
        newest_first: bool = True,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
    ) -> list[WorkSummary]:
        if limit < 1 or offset < 0:
            raise ValueError("limit は1以上、offset は0以上で指定してください")
        ordered = sorted(self._summaries, key=lambda s: s.created_at, reverse=newest_first)
        return ordered[offset : offset + limit]
