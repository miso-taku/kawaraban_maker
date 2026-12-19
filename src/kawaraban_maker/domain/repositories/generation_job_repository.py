"""生成ジョブリポジトリのインターフェース."""

from abc import ABC, abstractmethod
from uuid import UUID

from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob


class GenerationJobRepository(ABC):
    """生成ジョブ集約の保存・取得. 実装はinfrastructure層（R-05）."""

    @abstractmethod
    def find_by_id(self, job_id: UUID) -> GenerationJob | None:
        """ジョブを取得する. 未登録なら None."""

    @abstractmethod
    def find_active(self) -> list[GenerationJob]:
        """進行中（受付済み・実行中・キャンセル要求済み）のジョブを作成日時の昇順で返す."""

    @abstractmethod
    def save(self, job: GenerationJob) -> None:
        """ジョブを保存する. 既に保存済みなら置き換える."""
