"""部分再生成の実行（UC-04, UC-05）.

元バージョンの対象の構成要素だけを作り直し、組版して、元バージョンから派生した下書きにする。
対象外の構成要素は元バージョンから引き継ぐ（FR-305）。歴史考証は MVP では行わない（FR-308 は P1）。
遷移の判断（組版後に短縮するか・失敗するか）はドメインの GenerationJob に委ねる。
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace

from kawaraban_maker.application.errors import WorkNotFoundError
from kawaraban_maker.application.ports.agent_result import AgentResult
from kawaraban_maker.application.ports.generation_workflow import GenerationFailedError
from kawaraban_maker.application.ports.reporter import RevisionRequest, WrittenArticle
from kawaraban_maker.application.ports.typesetter import TypesetRequest
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob, NextAction
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from kawaraban_maker.domain.models.shared.medium import ElementKind, MediumSpec
from kawaraban_maker.domain.models.work.claim import ClaimKind
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin, ImageAsset
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.version_draft import ElementChanges, VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.services.font_scale_policy import FontScaleAction
from kawaraban_maker.domain.services.version_draft_factory import VersionDraftFactory
from kawaraban_maker.infrastructure.workflow.state import WorkflowDeps

OVERFLOW_MESSAGE = "文章が枠に収まりませんでした"
_IMAGE_KINDS = {
    ElementKind.BACKGROUND: AssetKind.BACKGROUND,
    ElementKind.ILLUSTRATION: AssetKind.ILLUSTRATION,
}


def plan_from_version(base: Version) -> EditorialPlan:
    """元バージョンから編集方針を復元する（編集方針は作品に保存しないため）.

    採用する事実は史実の記述、伝え方は元の記事の表題、挿絵の構図方針は元の画像生成指示。
    """
    research = base.research
    facts = tuple(c.text for c in research.claims if c.kind is ClaimKind.FACT)
    illustration = base.assets.illustration
    direction = (
        (illustration.prompt if illustration and illustration.prompt else research.summary)
        if MediumSpec.of(base.medium).has_illustration
        else None
    )
    return EditorialPlan(
        base.medium,
        f"元の記事「{base.article.title}」の伝え方を保つ",
        facts or (research.summary,),
        direction,
    )


@dataclass
class _Parts:
    """作り直している途中の構成要素."""

    written: WrittenArticle
    background: ImageAsset
    illustration: ImageAsset | None
    changed_text: set[ElementKind]
    changed_images: dict[ElementKind, ImageAsset]


class Regenerator:
    """部分再生成のジョブを実行して、組版済みの新しいバージョンの下書きを返す."""

    def __init__(self, deps: WorkflowDeps) -> None:
        self._deps = deps

    async def run(self, job: GenerationJob) -> VersionDraft:
        """Raises:
        WorkNotFoundError: 対象の作品がない場合.
        VersionNotFoundError: 元バージョンがない場合.
        GenerationFailedError: 組版で収まらない場合.
        AIServiceError / TypesettingError: AI・組版の失敗.
        """
        base = self._base(job)
        plan = plan_from_version(base)
        instruction = job.settings.additional_instruction
        parts = _Parts(
            WrittenArticle(base.article, base.research.claims),
            base.assets.background,
            base.assets.illustration,
            set(),
            {},
        )
        text_targets = frozenset(e for e in job.target_elements if e.is_text)
        if text_targets:
            await self._rewrite(
                job,
                base,
                plan,
                parts,
                RevisionRequest(text_targets, (), False, instruction),
                JobStep.WRITING,
            )
        for element in job.target_elements - text_targets:
            await self._redraw(job, plan, parts, element, instruction)
        composite, thumbnail = await self._typeset(job, base, plan, parts)
        draft = VersionDraftFactory().derive(
            base,
            self._changes(parts),
            VersionOriginKind.REGENERATION,
            instruction,
            job.settings,
        )
        return draft.with_rendered(composite, thumbnail)

    def _base(self, job: GenerationJob) -> Version:
        work = self._deps.works.find_by_id(_required(job.work_id))
        if work is None:
            raise WorkNotFoundError("再生成の対象の作品が見つかりません")
        return work.version_by_id(_required(job.base_version_id))

    async def _rewrite(
        self,
        job: GenerationJob,
        base: Version,
        plan: EditorialPlan,
        parts: _Parts,
        request: RevisionRequest,
        step: JobStep,
    ) -> None:
        self._enter(job, step)
        result: AgentResult[WrittenArticle] = await self._deps.reporter.revise(
            base.research, plan, parts.written, request
        )
        self._record(job, result.usages)
        parts.written = result.value
        parts.changed_text |= request.targets

    async def _redraw(
        self,
        job: GenerationJob,
        plan: EditorialPlan,
        parts: _Parts,
        element: ElementKind,
        instruction: str | None,
    ) -> None:
        self._enter(job, JobStep.ILLUSTRATING)
        kind = _IMAGE_KINDS[element]
        feedback = (instruction,) if instruction else ()
        result = await self._deps.illustrator.illustrate(plan, job.medium, kind, feedback)
        self._record(job, result.usages)
        image = result.value
        asset = self._deps.assets.put(image.png, kind, AssetOrigin.AI_GENERATED, image.prompt)
        parts.changed_images[element] = asset
        if kind is AssetKind.BACKGROUND:
            parts.background = asset
        else:
            parts.illustration = asset

    async def _typeset(
        self, job: GenerationJob, base: Version, plan: EditorialPlan, parts: _Parts
    ) -> tuple[ImageAsset, ImageAsset]:
        """組版する. 収まらなければ記者に短縮させて組版し直す（上限まで）."""
        deps = self._deps
        while True:
            self._enter(job, JobStep.TYPESETTING)
            result = await deps.typesetter.typeset(
                TypesetRequest(
                    article=parts.written.article,
                    publisher=base.publisher,
                    issue_date_text=base.issue_date.display_text,
                    background=parts.background,
                    illustration=parts.illustration,
                )
            )
            needs_shortening = result.decision.action is FontScaleAction.SHORTEN
            to_shorten = frozenset(e for e in result.decision.elements_to_shorten if e.is_text)
            if needs_shortening and not to_shorten:
                raise _overflow()
            action = job.decide_after_typeset(needs_shortening, deps.max_revisions)
            if action is NextAction.FAIL:
                raise _overflow()
            if action is not NextAction.REVISE:
                composite = deps.assets.put(
                    result.composite_png, AssetKind.COMPOSITE, AssetOrigin.RENDERED
                )
                thumbnail = deps.assets.put(
                    result.thumbnail_png, AssetKind.THUMBNAIL, AssetOrigin.RENDERED
                )
                return composite, thumbnail
            request = RevisionRequest(to_shorten, shorten=True)
            await self._rewrite(job, base, plan, parts, request, JobStep.REVISING)

    @staticmethod
    def _changes(parts: _Parts) -> ElementChanges:
        article = parts.written.article
        texts = {
            ElementKind.TITLE: article.title,
            ElementKind.HEADLINE: article.headline,
            ElementKind.BODY: article.body,
        }
        changed = {e: texts[e] for e in parts.changed_text}
        claims = tuple(c for c in parts.written.claims if c.target in parts.changed_text)
        return ElementChanges(
            title=changed.get(ElementKind.TITLE),
            headline=changed.get(ElementKind.HEADLINE),
            body=changed.get(ElementKind.BODY),
            background=parts.changed_images.get(ElementKind.BACKGROUND),
            illustration=parts.changed_images.get(ElementKind.ILLUSTRATION),
            claims=claims,
        )

    def _enter(self, job: GenerationJob, step: JobStep) -> None:
        job.enter_step(step)
        self._deps.jobs.save(job)

    def _record(self, job: GenerationJob, usages: Iterable[UsageRecord]) -> None:
        for usage in usages:
            job.record_usage(replace(usage, step=job.current_step or usage.step))
        self._deps.jobs.save(job)


def _overflow() -> GenerationFailedError:
    return GenerationFailedError(FailureReason(JobStep.TYPESETTING, OVERFLOW_MESSAGE, True))


def _required[T](value: T | None) -> T:
    if value is None:
        raise ValueError("部分再生成のジョブには作品が必要です")
    return value
