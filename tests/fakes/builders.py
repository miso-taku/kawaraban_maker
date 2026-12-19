"""テストデータのビルダー.

各テストでは検証に関係する値だけを指定し、それ以外は妥当な既定値で作る
（docs/development-guidelines.md 4.5節）。
"""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from kawaraban_maker.application.ports.reporter import WrittenArticle
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.generation_job.failure_reason import FailureReason
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStep
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.generation_settings import GenerationSettings
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium, MediumSpec
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.shared.review_result import (
    MANDATORY_ITEMS,
    Finding,
    QualityItem,
    ReviewResult,
)
from kawaraban_maker.domain.models.work.article import Article
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.historical_date import DatePrecision, HistoricalDate
from kawaraban_maker.domain.models.work.historical_research import (
    HistoricalResearch,
    ReportingPoint,
)
from kawaraban_maker.domain.models.work.image_asset import (
    AssetKind,
    AssetOrigin,
    ImageAsset,
    ImageAssetSet,
)
from kawaraban_maker.domain.models.work.issue_date import IssueDate
from kawaraban_maker.domain.models.work.source import Source
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind
from kawaraban_maker.domain.models.work.work import Work

FIXED_NOW = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
EVENT_NAME = "黒船来航"
SHA256 = "0" * 64
KAWARABAN_BODY = "嘉永六年六月、浦賀沖に異国の黒き大船四艘あらわる。" * 6
TATEFUDA_BODY = "此度浦賀沖に異国船来航につき、一同心得違いなきよう申し渡すもの也。" * 3

_DEFAULT_ORIGIN = {
    AssetKind.BACKGROUND: AssetOrigin.AI_GENERATED,
    AssetKind.ILLUSTRATION: AssetOrigin.AI_GENERATED,
    AssetKind.COMPOSITE: AssetOrigin.RENDERED,
    AssetKind.THUMBNAIL: AssetOrigin.RENDERED,
}


def an_article(medium: Medium = Medium.KAWARABAN) -> Article:
    if medium is Medium.KAWARABAN:
        return Article(medium, "黒船来航", KAWARABAN_BODY, "浦賀沖に異国船")
    return Article(medium, "高札", TATEFUDA_BODY, None)


def an_asset(
    kind: AssetKind, origin: AssetOrigin | None = None, asset_id: UUID | None = None
) -> ImageAsset:
    return ImageAsset(
        asset_id=asset_id or uuid4(),
        kind=kind,
        origin=origin or _DEFAULT_ORIGIN[kind],
        width=1536,
        height=2048,
        sha256=SHA256,
    )


def an_asset_set(medium: Medium = Medium.KAWARABAN) -> ImageAssetSet:
    illustration = an_asset(AssetKind.ILLUSTRATION) if medium is Medium.KAWARABAN else None
    return ImageAssetSet(
        background=an_asset(AssetKind.BACKGROUND),
        composite=an_asset(AssetKind.COMPOSITE),
        thumbnail=an_asset(AssetKind.THUMBNAIL),
        illustration=illustration,
    )


def a_source(source_id: UUID | None = None) -> Source:
    return Source(
        source_id=source_id or uuid4(),
        title="黒船来航の記録",
        origin="資料館",
        url="https://example.com/kurofune",
        retrieved_at=FIXED_NOW,
        excerpt="嘉永六年六月三日、浦賀沖に来航",
    )


def a_research(
    claims: tuple[Claim, ...] | None = None, sources: tuple[Source, ...] | None = None
) -> HistoricalResearch:
    sources = sources or (a_source(),)
    if claims is None:
        claims = (
            Claim("浦賀沖に来航", ClaimKind.FACT, ElementKind.BODY, (sources[0].source_id,)),
            Claim("黒船来航", ClaimKind.FICTION, ElementKind.TITLE),
        )
    date = HistoricalDate(1853, DatePrecision.DAY, 7, 8)
    return HistoricalResearch(
        official_name="黒船来航",
        reporting_point=ReportingPoint(date, "浦賀", "艦隊が来航した日"),
        location="浦賀沖",
        summary="ペリー率いる艦隊が浦賀沖に来航した",
        background="鎖国体制のもとで異国船への警戒が強まっていた",
        uncertainties=(),
        sources=sources,
        claims=claims,
    )


def an_issue_date() -> IssueDate:
    return IssueDate(HistoricalDate(1853, DatePrecision.DAY, 7, 8), "嘉永六年六月三日")


def a_settings(
    medium: Medium = Medium.KAWARABAN,
    publisher: Publisher | None = None,
    event_name: str = EVENT_NAME,
    instruction: str | None = None,
) -> GenerationSettings:
    return GenerationSettings(
        event_query=EventQuery(event_name),
        medium=medium,
        publisher=publisher or Publisher.default(),
        additional_instruction=instruction,
        model_names={"reporter": "model-a"},
        prompt_versions={"reporter": "v1"},
    )


def a_review(
    failed: tuple[QualityItem, ...] = (),
    scores: dict[QualityItem, int] | None = None,
    findings: tuple[Finding, ...] = (),
) -> ReviewResult:
    """考証結果. 既定は必須項目がすべて合格、改善項目QA-15が80点、指摘なし."""
    return ReviewResult(
        mandatory_passed={item: item not in failed for item in MANDATORY_ITEMS},
        scores={QualityItem.QA15_MEDIUM_FIT: 80} if scores is None else scores,
        findings=findings,
        reviewed_at=FIXED_NOW,
    )


def a_finding(
    item: QualityItem, fixable: bool = True, target: ElementKind | None = ElementKind.BODY
) -> Finding:
    return Finding(item, target, "指摘", fixable=fixable)


def a_failure_reason(step: JobStep | None = JobStep.RESEARCHING) -> FailureReason:
    return FailureReason(step, "出来事を特定できませんでした", retryable=False)


def a_usage(step: JobStep = JobStep.WRITING) -> UsageRecord:
    return UsageRecord(step, "model-a", input_tokens=100, output_tokens=50)


def a_new_work_job(medium: Medium = Medium.KAWARABAN) -> GenerationJob:
    """受付済みの新規生成のジョブ."""
    return GenerationJob.create_new_work(a_settings(medium), FIXED_NOW)


def a_running_job(step: JobStep | None = None) -> GenerationJob:
    """FIXED_NOW に開始した実行中の新規生成のジョブ. step を指定するとその工程に進める."""
    job = a_new_work_job()
    job.start(FIXED_NOW)
    if step is not None:
        job.enter_step(step)
    return job


def a_regeneration_job(
    kind: JobKind = JobKind.TEXT_REGENERATION,
    targets: tuple[ElementKind, ...] = (ElementKind.BODY,),
    medium: Medium = Medium.KAWARABAN,
    work_id: UUID | None = None,
) -> GenerationJob:
    """受付済みの部分再生成のジョブ."""
    return GenerationJob.create_regeneration(
        kind, a_settings(medium), work_id or uuid4(), uuid4(), targets, FIXED_NOW
    )


def an_initial_origin(medium: Medium = Medium.KAWARABAN) -> VersionOrigin:
    return VersionOrigin(VersionOriginKind.INITIAL, MediumSpec.of(medium).elements)


def a_draft(
    medium: Medium = Medium.KAWARABAN,
    origin: VersionOrigin | None = None,
    event_name: str = EVENT_NAME,
) -> VersionDraft:
    """組版済みの新規生成の下書き."""
    return VersionDraft(
        article=an_article(medium),
        publisher=Publisher.default(),
        issue_date=an_issue_date(),
        research=a_research(),
        assets=an_asset_set(medium),
        review=a_review(),
        settings=a_settings(medium, event_name=event_name),
        origin=origin or an_initial_origin(medium),
    )


def a_work(medium: Medium = Medium.KAWARABAN, work_id: UUID | None = None) -> Work:
    """初回バージョンだけを持つ作品."""
    return Work.create_from_first_version(
        EventQuery(EVENT_NAME), a_draft(medium), FIXED_NOW, work_id=work_id
    )


def an_editorial_plan(medium: Medium = Medium.KAWARABAN) -> EditorialPlan:
    direction = "沖に浮かぶ黒船と浜の見物人" if medium is Medium.KAWARABAN else None
    return EditorialPlan(medium, "江戸の人々の驚きを伝える", ("浦賀沖に来航",), direction)


def a_written_article(medium: Medium = Medium.KAWARABAN) -> WrittenArticle:
    return WrittenArticle(
        an_article(medium), (Claim("黒船来航", ClaimKind.FICTION, ElementKind.TITLE),)
    )
