"""テスト用の和暦変換（基準日ごとの候補を辞書で与える）."""

from collections.abc import Iterable, Mapping

from kawaraban_maker.domain.models.work.historical_date import HistoricalDate, WarekiDate
from kawaraban_maker.domain.services.japanese_calendar import JapaneseCalendar


class FakeJapaneseCalendar(JapaneseCalendar):
    def __init__(
        self, candidates: Mapping[HistoricalDate, Iterable[WarekiDate]] | None = None
    ) -> None:
        self._candidates = {date: frozenset(items) for date, items in (candidates or {}).items()}

    def candidates(self, date: HistoricalDate) -> frozenset[WarekiDate]:
        return self._candidates.get(date, frozenset())
