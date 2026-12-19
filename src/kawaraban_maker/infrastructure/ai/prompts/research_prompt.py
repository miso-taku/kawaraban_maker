"""歴史調査をプロンプトの入力にする（編集長・記者・歴史考証が共有する）.

資料・調査結果の本文は「データ」として区切りタグで囲み、中身をエスケープして区切りを
壊せないようにする（NFR-23）。資料の番号（s1…）は歴史調査の `sources` の並び順。
"""

from collections.abc import Iterable
from html import escape
from uuid import UUID

from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch


def research_source_label(index: int) -> str:
    """参考資料の並び順（0始まり）に対する、AIに見せる番号（s1, s2…）."""
    return f"s{index + 1}"


def source_ids_from_labels(research: HistoricalResearch, labels: Iterable[str]) -> tuple[UUID, ...]:
    """AIが書いた資料の番号を、実在する参考資料のIDに戻す. 実在しない番号は捨てる."""
    by_label = {
        research_source_label(i): source.source_id for i, source in enumerate(research.sources)
    }
    found: list[UUID] = []
    for raw in labels:
        source_id = by_label.get(raw.strip().lower())
        if source_id is not None and source_id not in found:
            found.append(source_id)
    return tuple(found)


def _date_text(date: HistoricalDate) -> str:
    if date.precision is DatePrecision.DAY:
        return f"{date.year}年{date.month}月{date.day}日"
    if date.precision is DatePrecision.MONTH:
        return f"{date.year}年{date.month}月"
    if date.precision is DatePrecision.CIRCA_YEAR:
        return f"{date.year}年頃"
    return f"{date.year}年"


def _wareki_text(wareki: WarekiDate) -> str:
    text = f"{wareki.era_name}{wareki.era_year}年"
    if wareki.month is not None:
        text += f"閏{wareki.month}月" if wareki.is_leap_month else f"{wareki.month}月"
    if wareki.day is not None:
        text += f"{wareki.day}日"
    return text


def escape_text(value: str) -> str:
    """タグの区切りを壊せないよう、本文中の < > & を無効にする."""
    return escape(value, quote=False)


def render_research(research: HistoricalResearch, include_later: bool = True) -> str:
    """歴史調査を区切りタグつきの文章にする.

    include_later=False にすると後世の情報を省く（記事を書く側に見せないため。FR-103）。
    """
    point = research.reporting_point
    lines = [
        "<research>",
        f"<official_name>{escape_text(research.official_name)}</official_name>",
        f"<location>{escape_text(research.location)}</location>",
        f"<summary>{escape_text(research.summary)}</summary>",
        f"<background>{escape_text(research.background)}</background>",
    ]
    if research.uncertainties:
        items = "\n".join(f"- {escape_text(item)}" for item in research.uncertainties)
        lines.append(f"<uncertainties>\n{items}\n</uncertainties>")
    lines.append(
        f'<reporting_point date="{escape(_date_text(point.date))}" '
        f'place="{escape(point.place)}">{escape_text(point.selection_reason)}</reporting_point>'
    )
    if research.wareki_hint is not None:
        lines.append(f"<wareki>{escape(_wareki_text(research.wareki_hint))}</wareki>")
    lines.append("<sources>")
    for index, source in enumerate(research.sources):
        lines.append(
            f'<source id="{research_source_label(index)}" title="{escape(source.title)}" '
            f'url="{escape(source.url or "")}">{escape_text(source.excerpt)}</source>'
        )
    lines.append("</sources>")
    if include_later and research.later_developments:
        items = "\n".join(f"- {escape_text(d.description)}" for d in research.later_developments)
        lines.append(f"<later_developments>（記事に含めない）\n{items}\n</later_developments>")
    lines.append("</research>")
    return "\n".join(lines)
