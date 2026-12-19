"""作品リポジトリのインターフェース."""

from abc import ABC, abstractmethod
from uuid import UUID

from kawaraban_maker.domain.models.work.work import Work


class WorkRepository(ABC):
    """作品集約の保存・取得. 実装はinfrastructure層（R-05）."""

    @abstractmethod
    def find_by_id(self, work_id: UUID) -> Work | None:
        """作品を取得する. 未登録なら None."""

    @abstractmethod
    def save(self, work: Work) -> None:
        """作品と、未保存のバージョンを保存する. 保存済みバージョンは更新しない（FR-304）."""

    @abstractmethod
    def delete(self, work_id: UUID) -> None:
        """作品と全バージョンを削除する. 存在しない識別子でもエラーにしない."""
