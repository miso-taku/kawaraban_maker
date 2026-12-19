"""発行日."""

from dataclasses import dataclass, replace

from kawaraban_maker.domain.models.work.historical_date import HistoricalDate


@dataclass(frozen=True)
class IssueDate:
    """発行日. 内部の基準日と作品上の暦文字列を分けて持つ.

    表記はドメインサービス IssueDateNotation（R-04）が決める。
    """

    date: HistoricalDate
    display_text: str  # 作品上の表記（例: 嘉永六年六月三日 / 紀元前二五六〇年頃）

    def __post_init__(self) -> None:
        if not self.display_text.strip():
            raise ValueError("発行日の表記は必須です")

    def with_display_text(self, display_text: str) -> "IssueDate":
        """基準日を変えずに表記だけを差し替える（手動編集: FR-306）."""
        return replace(self, display_text=display_text)
