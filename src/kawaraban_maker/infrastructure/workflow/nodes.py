"""生成ワークフローのノード（Pydantic Graph）.

遷移の判断（考証後・組版後に進む／修正する／失敗する）はドメインの GenerationJob に委ね、
ノードは工程の記録・エージェントの呼び出し・成果物の受け渡しだけを行う。
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Iterable
from dataclasses import dataclass, replace

from pydantic_graph import BaseNode, End, GraphRunContext

from kawaraban_maker.application.ports.agent_result import AgentResult
from kawaraban_maker.application.ports.generation_workflow import GenerationFailedError
from kawaraban_maker.application.ports.illustrator import GeneratedImage
from kawaraban_maker.application.ports.reporter import RevisionRequest, WrittenArticle
from kawaraban_maker.application.ports.typesetter import TypesetRequest
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.generation_job import NextAction
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from kawaraban_maker.domain.models.shared.medium import ElementKind, MediumSpec
from kawaraban_maker.domain.models.shared.review_result import Finding, ReviewVerdict
from kawaraban_maker.domain.models.work.image_asset import (
    AssetKind,
    AssetOrigin,
    ImageAsset,
    ImageAssetSet,
)
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind
from kawaraban_maker.domain.services.font_scale_policy import FontScaleAction
from kawaraban_maker.infrastructure.workflow.state import (
    GenerationState,
    RevisionReason,
    WorkflowDeps,
)

UNFIXABLE_MESSAGE = "歴史考証で修正できない問題が見つかりました"
REVISION_LIMIT_MESSAGE = "歴史考証の修正が上限に達しました"
OVERFLOW_MESSAGE = "文章が枠に収まりませんでした"
MAX_FINDINGS_IN_MESSAGE = 3

Context = GraphRunContext[GenerationState, WorkflowDeps]


def _enter(ctx: Context, step: JobStep) -> None:
    ctx.state.job.enter_step(step)
    ctx.deps.jobs.save(ctx.state.job)


def _record(ctx: Context, usages: Iterable[UsageRecord]) -> None:
    """利用量を、記録した時点の工程の利用量としてジョブに記録して保存する."""
    job = ctx.state.job
    for usage in usages:
        step = job.current_step or usage.step
        job.record_usage(replace(usage, step=step))
    ctx.deps.jobs.save(job)


def _put_illustration(ctx: Context, image: GeneratedImage) -> None:
    asset = ctx.deps.assets.put(
        image.png, AssetKind.ILLUSTRATION, AssetOrigin.AI_GENERATED, image.prompt
    )
    ctx.state.illustration = asset
    ctx.state.illustration_png = image.png


def _fail(step: JobStep, message: str, findings: tuple[Finding, ...] = ()) -> GenerationFailedError:
    if findings:
        main = "／".join(f.description for f in findings[:MAX_FINDINGS_IN_MESSAGE])
        message = f"{message}（主な指摘: {main}）"
    return GenerationFailedError(FailureReason(step, message, retryable=True))


@dataclass
class Research(BaseNode[GenerationState, WorkflowDeps, VersionDraft]):
    """出来事を調べ、発行日の表記を決める."""

    async def run(self, ctx: Context) -> Plan:
        _enter(ctx, JobStep.RESEARCHING)
        settings = ctx.state.job.settings
        result = await ctx.deps.history_researcher.research(settings.event_query, settings.medium)
        _record(ctx, result.usages)
        research = result.value
        notation = ctx.deps.issue_date_notation.notate(
            research.reporting_point.date, research.wareki_hint
        )
        if notation.note is not None:
            research = replace(research, uncertainties=(*research.uncertainties, notation.note))
        ctx.state.research = research
        ctx.state.issue_date = notation.issue_date
        return Plan()


@dataclass
class Plan(BaseNode[GenerationState, WorkflowDeps, VersionDraft]):
    """媒体に合った編集方針を決める."""

    async def run(self, ctx: Context) -> Compose:
        _enter(ctx, JobStep.PLANNING)
        settings = ctx.state.job.settings
        result = await ctx.deps.editor_in_chief.plan(
            ctx.state.require_research(), settings.medium, settings.publisher
        )
        _record(ctx, result.usages)
        ctx.state.plan = result.value
        return Compose()


async def _gather_first_error[A, B](
    first: Awaitable[A], second: Awaitable[B] | None
) -> tuple[A, B | None]:
    """2つを並列に実行する. 片方が失敗したら他方を取り消し、元の例外を送出する."""
    try:
        async with asyncio.TaskGroup() as group:
            task_a = group.create_task(_as_coroutine(first))
            task_b = group.create_task(_as_coroutine(second)) if second is not None else None
    except ExceptionGroup as errors:
        raise _first_leaf(errors) from None
    return task_a.result(), task_b.result() if task_b is not None else None


async def _as_coroutine[T](awaitable: Awaitable[T]) -> T:
    return await awaitable


def _first_leaf(group: BaseExceptionGroup[BaseException]) -> BaseException:
    """最初の例外を取り出す. 両方が同時に失敗した場合はどちらでもよい（どちらも失敗理由になる）."""
    error = group.exceptions[0]
    return _first_leaf(error) if isinstance(error, BaseExceptionGroup) else error


@dataclass
class Compose(BaseNode[GenerationState, WorkflowDeps, VersionDraft]):
    """既定の背景を置き、記事の執筆と挿絵の生成を並列に行う."""

    async def run(self, ctx: Context) -> Review:
        state, deps = ctx.state, ctx.deps
        medium = state.job.settings.medium
        state.background = deps.assets.put(
            deps.typesetter.default_background(medium),
            AssetKind.BACKGROUND,
            AssetOrigin.TEMPLATE_DEFAULT,
        )
        plan = state.require_plan()
        _enter(ctx, JobStep.WRITING)
        illustrate = (
            deps.illustrator.illustrate(plan, medium, AssetKind.ILLUSTRATION)
            if MediumSpec.of(medium).has_illustration
            else None
        )
        written, illustration = await _gather_first_error(
            deps.reporter.write(state.require_research(), plan), illustrate
        )
        _record(ctx, written.usages)
        state.written = written.value
        if illustration is not None:
            _enter(ctx, JobStep.ILLUSTRATING)
            _record(ctx, illustration.usages)
            _put_illustration(ctx, illustration.value)
        return Review()


@dataclass
class Review(BaseNode[GenerationState, WorkflowDeps, VersionDraft]):
    """歴史考証を行い、合格なら組版へ、要修正なら修正へ進む."""

    async def run(self, ctx: Context) -> Typeset | Revise:
        state, deps = ctx.state, ctx.deps
        _enter(ctx, JobStep.REVIEWING)
        result = await deps.historical_reviewer.review(
            state.require_research(), state.require_written(), state.illustration_png
        )
        _record(ctx, result.usages)
        review = result.value
        state.review = review
        action = state.job.decide_after_review(review, deps.score_threshold, deps.max_revisions)
        if action is NextAction.PROCEED_TO_TYPESET:
            return Typeset()
        if action is NextAction.REVISE:
            state.last_revision_reason = RevisionReason.REVIEW
            targets = review.revision_targets(state.job.settings.medium)
            return Revise(targets, review.findings)
        if review.verdict(deps.score_threshold) is ReviewVerdict.UNFIXABLE:
            raise _fail(JobStep.REVIEWING, UNFIXABLE_MESSAGE, review.findings)
        if state.last_revision_reason is RevisionReason.SHORTEN:
            raise _fail(JobStep.REVIEWING, OVERFLOW_MESSAGE)
        raise _fail(JobStep.REVIEWING, REVISION_LIMIT_MESSAGE, review.findings)


@dataclass
class Revise(BaseNode[GenerationState, WorkflowDeps, VersionDraft]):
    """対象の構成要素（文章・挿絵）だけを作り直し、再考証する."""

    targets: frozenset[ElementKind]
    findings: tuple[Finding, ...] = ()
    shorten: bool = False

    async def run(self, ctx: Context) -> Review:
        state, deps = ctx.state, ctx.deps
        _enter(ctx, JobStep.REVISING)
        plan = state.require_plan()
        text_targets = frozenset(element for element in self.targets if element.is_text)
        if text_targets:
            request = RevisionRequest(text_targets, self.findings, self.shorten)
            written: AgentResult[WrittenArticle] = await deps.reporter.revise(
                state.require_research(), plan, state.require_written(), request
            )
            _record(ctx, written.usages)
            state.written = written.value
        if ElementKind.ILLUSTRATION in self.targets:
            feedback = tuple(
                f.description for f in self.findings if f.target is ElementKind.ILLUSTRATION
            )
            image = await deps.illustrator.illustrate(
                plan, state.job.settings.medium, AssetKind.ILLUSTRATION, feedback
            )
            _record(ctx, image.usages)
            _put_illustration(ctx, image.value)
        return Review()


@dataclass
class Typeset(BaseNode[GenerationState, WorkflowDeps, VersionDraft]):
    """紙面を組版する. 枠に収まらなければ本文などを短くして再考証する."""

    async def run(self, ctx: Context) -> Revise | End[VersionDraft]:
        state, deps = ctx.state, ctx.deps
        _enter(ctx, JobStep.TYPESETTING)
        written = state.require_written()
        result = await deps.typesetter.typeset(
            TypesetRequest(
                article=written.article,
                publisher=state.job.settings.publisher,
                issue_date_text=state.require_issue_date().display_text,
                background=state.require_background(),
                illustration=state.illustration,
            )
        )
        needs_shortening = result.decision.action is FontScaleAction.SHORTEN
        to_shorten = frozenset(e for e in result.decision.elements_to_shorten if e.is_text)
        if needs_shortening and not to_shorten:
            raise _fail(JobStep.TYPESETTING, OVERFLOW_MESSAGE)
        action = state.job.decide_after_typeset(needs_shortening, deps.max_revisions)
        if action is NextAction.REVISE:
            state.last_revision_reason = RevisionReason.SHORTEN
            return Revise(to_shorten, shorten=True)
        if action is NextAction.FAIL:
            raise _fail(JobStep.TYPESETTING, OVERFLOW_MESSAGE)
        composite = deps.assets.put(result.composite_png, AssetKind.COMPOSITE, AssetOrigin.RENDERED)
        thumbnail = deps.assets.put(result.thumbnail_png, AssetKind.THUMBNAIL, AssetOrigin.RENDERED)
        return End(_draft(state, composite, thumbnail))


def _draft(state: GenerationState, composite: ImageAsset, thumbnail: ImageAsset) -> VersionDraft:
    """組版済みの新規生成の下書き. 記述は記者の分類、考証は最後の結果を使う."""
    settings = state.job.settings
    spec = MediumSpec.of(settings.medium)
    written = state.require_written()
    text_elements = frozenset(element for element in spec.elements if element.is_text)
    return VersionDraft(
        article=written.article,
        publisher=settings.publisher,
        issue_date=state.require_issue_date(),
        research=state.require_research().replace_claims(text_elements, written.claims),
        assets=ImageAssetSet(
            background=state.require_background(),
            composite=composite,
            thumbnail=thumbnail,
            illustration=state.illustration,
        ),
        review=state.review,
        settings=settings,
        origin=VersionOrigin(VersionOriginKind.INITIAL, spec.elements),
    )
