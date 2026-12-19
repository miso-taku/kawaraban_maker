"""手動編集のユースケースの入力."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class EditRequest:
    """手動編集の入力（未検証）. 変更する項目だけを指定する（None は変更しない）."""

    work_id: UUID
    number: int
    title: str | None = None
    headline: str | None = None
    body: str | None = None
    publisher: str | None = None
    issue_date_text: str | None = None
