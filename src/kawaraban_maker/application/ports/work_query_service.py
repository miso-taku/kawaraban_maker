"""作品一覧の読み取りモデルとクエリのポート（functional-design.md 4.2節）."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from kawaraban_maker.domain.models.shared.medium import Medium

DEFAULT_LIMIT = 50


@dataclass(frozen=True)
class WorkSummary:
    """作品一覧の1行（読み取りモデル）. 値は最新バージョンのもの."""

    work_id: UUID
    event_query: str  # 出来事名
    official_name: str  # 出来事の正式名称
    medium: Medium
    issue_date_text: str  # 発行日の表記
    latest_version_number: int
    thumbnail_asset_id: UUID
    created_at: datetime  # 生成日時


class WorkQueryService(ABC):
    """作品一覧を、作品集約を組み立てずに取得する（FR-407）."""

    @abstractmethod
    def list_summaries(
        self,
        keyword: str | None = None,
        medium: Medium | None = None,
        newest_first: bool = True,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
    ) -> list[WorkSummary]:
        """作品一覧を生成日時の順に返す.

        Args:
            keyword: 出来事名・正式名称の部分一致（空白だけなら指定なし。FR-408はP1）.
            medium: 媒体での絞り込み.
            newest_first: True なら新しい順.
            limit: 最大件数（1以上）.
            offset: 読み飛ばす件数（0以上）.

        Raises:
            ValueError: limit が1未満、または offset が負の場合.
        """
