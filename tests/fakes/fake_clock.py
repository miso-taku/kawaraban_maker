"""テスト用の時刻（固定・手動で進める）."""

from datetime import datetime, timedelta

from kawaraban_maker.application.ports.clock import Clock
from tests.fakes.builders import FIXED_NOW


class FakeClock(Clock):
    def __init__(self, now: datetime = FIXED_NOW) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta
