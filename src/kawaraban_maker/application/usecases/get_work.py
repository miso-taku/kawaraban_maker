"""作品とバージョン一覧を取得する."""

from uuid import UUID

from kawaraban_maker.application.dto.work_views import WorkView
from kawaraban_maker.application.usecases._find_work import find_work
from kawaraban_maker.domain.repositories.work_repository import WorkRepository


class GetWork:
    def __init__(self, works: WorkRepository) -> None:
        self._works = works

    def execute(self, work_id: UUID) -> WorkView:
        """Raises: WorkNotFoundError: 作品がない場合."""
        return WorkView.of(find_work(self._works, work_id))
