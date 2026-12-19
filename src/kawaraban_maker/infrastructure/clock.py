"""実際の時刻."""

from datetime import UTC, datetime

from kawaraban_maker.application.ports.clock import Clock


class SystemClock(Clock):
    """UTCのタイムゾーン付きの現在時刻を返す."""

    def now(self) -> datetime:
        return datetime.now(UTC)
