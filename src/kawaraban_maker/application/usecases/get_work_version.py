"""UC-08 バージョンを閲覧する."""

from uuid import UUID

from kawaraban_maker.application.dto.work_views import WorkVersionView
from kawaraban_maker.application.usecases._find_work import find_work
from kawaraban_maker.domain.repositories.work_repository import WorkRepository


class GetWorkVersion:
    def __init__(self, works: WorkRepository) -> None:
        self._works = works

    def execute(self, work_id: UUID, number: int) -> WorkVersionView:
        """Raises: WorkNotFoundError: 作品がない場合. VersionNotFoundError: バージョンがない場合."""
        work = find_work(self._works, work_id)
        return WorkVersionView.of(work, work.version(number))
