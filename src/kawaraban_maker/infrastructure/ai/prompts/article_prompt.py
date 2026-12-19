"""記事と記述の分類をプロンプトの入力にする（記者の書き直し・歴史考証が共有する）."""

from kawaraban_maker.application.ports.reporter import WrittenArticle
from kawaraban_maker.domain.models.work.claim import Claim
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.infrastructure.ai.prompts.research_prompt import (
    escape_text,
    research_source_label,
)


def _render_claims(claims: tuple[Claim, ...], research: HistoricalResearch) -> str:
    labels = {s.source_id: research_source_label(i) for i, s in enumerate(research.sources)}
    lines = []
    for claim in claims:
        ids = ",".join(labels[i] for i in claim.source_ids if i in labels)
        lines.append(
            f"- [{claim.kind.value}/{claim.target.value}] {escape_text(claim.text)} ({ids})"
        )
    return "\n".join(lines)


def render_article(written: WrittenArticle, research: HistoricalResearch) -> str:
    """記事の文章と記述の分類（根拠資料は s1… の番号）を、区切りタグつきの文章にする."""
    article = written.article
    headline = (
        f"<headline>{escape_text(article.headline)}</headline>\n"
        if article.headline is not None
        else ""
    )
    return (
        "<current_article>\n"
        f"<title>{escape_text(article.title)}</title>\n{headline}"
        f"<body>{escape_text(article.body)}</body>\n"
        f"<claims>\n{_render_claims(written.claims, research)}\n</claims>\n"
        "</current_article>"
    )
