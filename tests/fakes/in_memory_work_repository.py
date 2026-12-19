"""テスト用の作品リポジトリ（インメモリ）."""

from uuid import UUID

from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.domain.repositories.work_repository import WorkRepository


def _copy(work: Work) -> Work:
    # バージョンは不変なので、作品を組み立て直せば呼び出し側の変更と切り離せる
    return Work.reconstruct(work.id, work.event_query, work.medium, work.created_at, work.versions)


class InMemoryWorkRepository(WorkRepository):
    def __init__(self) -> None:
        self._works: dict[UUID, Work] = {}

    def find_by_id(self, work_id: UUID) -> Work | None:
        work = self._works.get(work_id)
        return _copy(work) if work is not None else None

    def save(self, work: Work) -> None:
        self._works[work.id] = _copy(work)

    def delete(self, work_id: UUID) -> None:
        self._works.pop(work_id, None)
