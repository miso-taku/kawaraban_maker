"""発行日のテスト."""

import pytest

from kawaraban_maker.domain.models.work.historical_date import DatePrecision, HistoricalDate
from kawaraban_maker.domain.models.work.issue_date import IssueDate

BASE = HistoricalDate(1853, DatePrecision.DAY, 7, 8)


def test_基準日と作品上の表記を分けて持つ() -> None:
    issue_date = IssueDate(BASE, "嘉永六年六月三日")

    assert issue_date.date == BASE
    assert issue_date.display_text == "嘉永六年六月三日"


def test_表記が空白のみの場合ValueErrorになる() -> None:
    with pytest.raises(ValueError, match="発行日の表記は必須"):
        IssueDate(BASE, "  ")


def test_表記だけを差し替えても基準日は変わらない() -> None:
    replaced = IssueDate(BASE, "嘉永六年六月三日").with_display_text("嘉永六年")

    assert replaced.date == BASE
    assert replaced.display_text == "嘉永六年"
