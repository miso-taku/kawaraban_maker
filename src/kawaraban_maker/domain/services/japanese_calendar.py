"""和暦変換のインターフェース. 元号表を持つ実装は infrastructure 層（TableJapaneseCalendar）."""

from abc import ABC, abstractmethod

from kawaraban_maker.domain.models.work.historical_date import HistoricalDate, WarekiDate


class JapaneseCalendar(ABC):
    """和暦変換."""

    @abstractmethod
    def candidates(self, date: HistoricalDate) -> frozenset[WarekiDate]:
        """基準日に当たりうる和暦の元号と年（月日なし）を返す.

        改元の年・南北朝・旧暦の年の境目では複数になる。一意かどうかの判断は
        発行日の表記（IssueDateNotation）が行う。大宝より前・変換できない日付は空。
        """
