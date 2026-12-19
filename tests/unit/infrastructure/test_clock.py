"""実際の時刻のテスト."""

from datetime import UTC, timedelta

from kawaraban_maker.infrastructure.clock import SystemClock


def test_UTCのタイムゾーン付きの時刻を返す() -> None:
    now = SystemClock().now()

    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)
    assert now.tzinfo is UTC
