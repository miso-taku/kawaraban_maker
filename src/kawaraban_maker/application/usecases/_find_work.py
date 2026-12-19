"""作品の取得（閲覧のユースケースで共通）."""

from uuid import UUID

from kawaraban_maker.application.errors import WorkNotFoundError
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.domain.repositories.work_repository import WorkRepository


def find_work(works: WorkRepository, work_id: UUID) -> Work:
    """Raises: WorkNotFoundError: 作品がない場合."""
    work = works.find_by_id(work_id)
    if work is None:
        raise WorkNotFoundError("作品が見つかりません")
    return work
