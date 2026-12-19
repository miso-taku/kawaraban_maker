"""時刻のポート."""

from abc import ABC, abstractmethod
from datetime import datetime


class Clock(ABC):
    """現在時刻を返す. テストで時刻を固定するために抽象化する."""

    @abstractmethod
    def now(self) -> datetime:
        """タイムゾーン付きの現在時刻."""
