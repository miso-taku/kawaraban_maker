"""UC-09 歴史解説を取得する."""

from uuid import UUID

from kawaraban_maker.application.dto.commentary_views import CommentaryView
from kawaraban_maker.application.usecases._find_work import find_work
from kawaraban_maker.domain.repositories.work_repository import WorkRepository


class GetHistoricalCommentary:
    def __init__(self, works: WorkRepository) -> None:
        self._works = works

    def execute(self, work_id: UUID, number: int) -> CommentaryView:
        """Raises: WorkNotFoundError: 作品がない場合. VersionNotFoundError: バージョンがない場合."""
        return CommentaryView.of(find_work(self._works, work_id).version(number))
