"""記者の出力 → WrittenArticle の変換.

書き直しでは、対象の構成要素の文章と記述だけを出力から取り、対象外は現在のものを維持する（FR-305）。
"""

from kawaraban_maker.application.ports.reporter import RevisionRequest, WrittenArticle
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium, MediumSpec
from kawaraban_maker.domain.models.work.article import Article
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.prompts.research_prompt import source_ids_from_labels
from kawaraban_maker.infrastructure.ai.schemas.reporter_output import ClaimOutput, ReporterOutput


def _claims(output: ReporterOutput, research: HistoricalResearch, medium: Medium) -> list[Claim]:
    spec = MediumSpec.of(medium)
    claims: list[Claim] = []
    for item in output.claims:
        target = ElementKind(item.target)
        if not item.text.strip() or not spec.has(target):
            continue  # 本文のない記述・媒体にない構成要素の記述は捨てる
        claims.append(_claim(item, target, research))
    return claims


def _claim(item: ClaimOutput, target: ElementKind, research: HistoricalResearch) -> Claim:
    source_ids = source_ids_from_labels(research, item.source_ids)
    return Claim.classified(item.text, ClaimKind(item.kind), target, source_ids, item.note.strip())


def map_written_article(
    output: ReporterOutput, research: HistoricalResearch, medium: Medium
) -> WrittenArticle:
    """出力から記事と記述の分類を作る.

    Raises:
        MalformedOutputError: 記事として成り立たない（表題・本文が空、見出しがない、長すぎる）。
    """
    headline = output.headline if MediumSpec.of(medium).has(ElementKind.HEADLINE) else None
    try:
        article = Article(medium, output.title, output.body, headline)
        return WrittenArticle(article, tuple(_claims(output, research, medium)))
    except ValueError as error:
        raise MalformedOutputError(str(error)) from error


def _text_of(output: ReporterOutput, element: ElementKind) -> str:
    text = {
        ElementKind.TITLE: output.title,
        ElementKind.HEADLINE: output.headline,
        ElementKind.BODY: output.body,
    }[element]
    if text is None or not text.strip():
        raise MalformedOutputError(f"書き直した{element.value}がありません")
    return text


def map_revised_article(
    output: ReporterOutput,
    research: HistoricalResearch,
    current: WrittenArticle,
    request: RevisionRequest,
) -> WrittenArticle:
    """対象の構成要素だけを出力で置き換えた記事を作る. 対象外の文章と記述は維持する.

    Raises:
        MalformedOutputError: 対象の文章が出力にない・空、または記事として成り立たない。
    """
    medium = current.article.medium
    spec = MediumSpec.of(medium)
    targets = {element for element in request.targets if spec.has(element)}
    if not targets:
        raise MalformedOutputError("書き直せる対象が媒体にありません")
    try:
        article = current.article
        for element in sorted(targets, key=lambda e: e.value):
            article = article.replace_element(element, _text_of(output, element))
        kept = [claim for claim in current.claims if claim.target not in targets]
        renewed = [c for c in _claims(output, research, medium) if c.target in targets]
        missing = targets - {claim.target for claim in renewed}
        if missing:
            names = "・".join(sorted(element.value for element in missing))
            raise MalformedOutputError(f"書き直した{names}の記述の分類がありません")
        return WrittenArticle(article, (*kept, *renewed))
    except MalformedOutputError:
        raise
    except ValueError as error:
        raise MalformedOutputError(str(error)) from error
