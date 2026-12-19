"""フェイクAI. APIキーなしで生成の流れを試すための決定的なエージェント.

出来事名に次の語を含めると、失敗や修正の経路を再現できる。
- 「存在しない」: 歴史調査で出来事を特定できない
- 「資料不足」: 歴史調査で資料が足りない
- 「要修正」: 初回の歴史考証だけ本文の修正を求める
"""

import hashlib
import io
import random
from uuid import NAMESPACE_URL, uuid5

from PIL import Image, ImageDraw

from kawaraban_maker.application.ports.agent_result import AgentResult
from kawaraban_maker.application.ports.clock import Clock
from kawaraban_maker.application.ports.editor_in_chief import EditorInChief
from kawaraban_maker.application.ports.historical_reviewer import HistoricalReviewer
from kawaraban_maker.application.ports.history_researcher import HistoryResearcher
from kawaraban_maker.application.ports.illustrator import GeneratedImage, Illustrator
from kawaraban_maker.application.ports.reporter import Reporter, RevisionRequest, WrittenArticle
from kawaraban_maker.domain.exceptions import EventNotIdentifiedError, InsufficientSourcesError
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.usage_record import UsageRecord
from kawaraban_maker.domain.models.shared.event_query import EventQuery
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
from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.historical_research import (
    HistoricalResearch,
    ReportingPoint,
)
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.domain.models.work.source import Source
from kawaraban_maker.infrastructure.clock import SystemClock

FAKE_MODEL_NAMES = {
    "history_researcher": "fake-researcher",
    "editor_in_chief": "fake-editor",
    "reporter": "fake-reporter",
    "illustrator": "fake-illustrator",
    "historical_reviewer": "fake-reviewer",
}
FAKE_PROMPT_VERSIONS = {role: "fake-v1" for role in FAKE_MODEL_NAMES}

NOT_IDENTIFIED_TRIGGER = "存在しない"
INSUFFICIENT_TRIGGER = "資料不足"
NEEDS_REVISION_TRIGGER = "要修正"

ILLUSTRATION_SIZE = (1024, 1024)
SHORTEN_STEP = 40  # 短縮1回で減らす本文の文字数
NO_TEXT_INSTRUCTION = "文字・記号・印章を描かない"

_BODY_SENTENCES = (
    "浦賀の沖に見慣れぬ黒き船四艘あらわれ、煙を吐きて進むさま、まことに城のごとし。",
    "浜には見物の者ども押し寄せ、役人衆は急ぎ早馬を江戸へ走らせたり。",
)
_REVISED_BODY_SENTENCES = (
    "浦賀沖に異国の大船四艘が姿を見せ、黒煙を上げて碇を下ろしたと伝う。",
    "人々は浜に集い、奉行所は江戸へ急使を立てて備えを固めたり。",
)


def _usage(role: str, step: JobStep, image_count: int = 0) -> UsageRecord:
    tokens = (0, 0) if image_count else (1200, 400)
    return UsageRecord(step, FAKE_MODEL_NAMES[role], tokens[0], tokens[1], image_count)


class FakeHistoryResearcher(HistoryResearcher):
    """黒船来航の固定データを、入力した出来事名で返す."""

    def __init__(self, clock: Clock | None = None) -> None:
        self._clock = clock or SystemClock()

    async def research(
        self, event_query: EventQuery, medium: Medium
    ) -> AgentResult[HistoricalResearch]:
        name = event_query.text
        if NOT_IDENTIFIED_TRIGGER in name:
            raise EventNotIdentifiedError(f"フェイクAI: 出来事を特定できません（{name}）")
        if INSUFFICIENT_TRIGGER in name:
            raise InsufficientSourcesError(f"フェイクAI: 資料が足りません（{name}）")
        source = Source(
            source_id=uuid5(NAMESPACE_URL, f"fake-source:{name}"),
            title="フェイクAIの参考資料（黒船来航）",
            origin="フェイクAI",
            url=None,
            retrieved_at=self._clock.now(),
            excerpt="嘉永六年六月、米国の艦隊四隻が浦賀沖に来航した。",
        )
        research = HistoricalResearch(
            official_name=name,
            reporting_point=ReportingPoint(
                HistoricalDate(1853, DatePrecision.DAY, 7, 8), "浦賀", "艦隊が来航した日"
            ),
            location="相模国浦賀沖",
            summary="米国の艦隊が浦賀沖に来航し、開国を求めた",
            background="鎖国のもとで異国船への警戒が強まっていた",
            uncertainties=(),
            sources=(source,),
            claims=(),
            wareki_hint=WarekiDate("嘉永", 6, 6, 3),
        )
        return AgentResult(research, [_usage("history_researcher", JobStep.RESEARCHING)])


class FakeEditorInChief(EditorInChief):
    async def plan(
        self, research: HistoricalResearch, medium: Medium, publisher: Publisher
    ) -> AgentResult[EditorialPlan]:
        direction = (
            f"{research.location}に浮かぶ黒船と浜の見物人"
            if MediumSpec.of(medium).has_illustration
            else None
        )
        angle = (
            "江戸の人々の驚きを伝える" if medium is Medium.KAWARABAN else "公儀の布告として告げる"
        )
        plan = EditorialPlan(medium, angle, (research.summary,), direction)
        return AgentResult(plan, [_usage("editor_in_chief", JobStep.PLANNING)])


def _body(sentences: tuple[str, ...], length: int) -> str:
    text = "".join(sentences)
    while len(text) < length:
        text += "".join(sentences)
    return text[: length - 1] + "。"


class FakeReporter(Reporter):
    """媒体仕様の文字数で記事を書く. 短縮のたびに本文を SHORTEN_STEP 文字ずつ短くする."""

    async def write(
        self, research: HistoricalResearch, plan: EditorialPlan
    ) -> AgentResult[WrittenArticle]:
        spec = MediumSpec.of(plan.medium)
        article = Article(
            plan.medium,
            "黒船来航" if plan.medium is Medium.KAWARABAN else "異国船来航の触",
            _body(_BODY_SENTENCES, spec.body_length.maximum - 20),
            "浦賀沖に黒船四艘" if spec.headline_length is not None else None,
        )
        written = WrittenArticle(article, self._claims(research, article))
        return AgentResult(written, [_usage("reporter", JobStep.WRITING)])

    async def revise(
        self,
        research: HistoricalResearch,
        plan: EditorialPlan,
        current: WrittenArticle,
        request: RevisionRequest,
    ) -> AgentResult[WrittenArticle]:
        spec = MediumSpec.of(plan.medium)
        old = current.article
        title, headline, body = old.title, old.headline, old.body
        if ElementKind.TITLE in request.targets:
            title = "黒船来たる" if title != "黒船来たる" else "黒船来航"
        if ElementKind.HEADLINE in request.targets and headline is not None:
            headline = "異国の大船浦賀に" if headline != "異国の大船浦賀に" else "浦賀沖に黒船四艘"
        if ElementKind.BODY in request.targets:
            if request.shorten:
                length = max(spec.body_length.minimum, len(body) - SHORTEN_STEP)
                body = _body(_BODY_SENTENCES, length)
            else:
                body = _body(_REVISED_BODY_SENTENCES, len(body))
        article = Article(old.medium, title, body, headline)
        written = WrittenArticle(article, self._claims(research, article))
        return AgentResult(written, [_usage("reporter", JobStep.REVISING)])

    @staticmethod
    def _claims(research: HistoricalResearch, article: Article) -> tuple[Claim, ...]:
        source_ids = (research.sources[0].source_id,)
        claims = [
            Claim("浦賀沖に異国の艦隊が来航した", ClaimKind.FACT, ElementKind.BODY, source_ids),
            Claim("見物人が浜に押し寄せた", ClaimKind.INFERENCE, ElementKind.BODY),
            Claim(article.title, ClaimKind.FICTION, ElementKind.TITLE, note="瓦版風の表題"),
        ]
        if article.headline is not None:
            claims.append(Claim(article.headline, ClaimKind.FICTION, ElementKind.HEADLINE))
        return tuple(claims)


class FakeIllustrator(Illustrator):
    """文字を含まない木版画風の図形を、画像生成指示から決定的に描く."""

    def __init__(self, page_size: tuple[int, int]) -> None:
        self._page_size = page_size

    async def illustrate(
        self,
        plan: EditorialPlan,
        medium: Medium,
        kind: AssetKind,
        feedback: tuple[str, ...] = (),
    ) -> AgentResult[GeneratedImage]:
        if kind is AssetKind.ILLUSTRATION:
            if not MediumSpec.of(medium).has_illustration:
                raise ValueError("挿絵のない媒体の挿絵は描けません")
            size, subject = ILLUSTRATION_SIZE, plan.illustration_direction or plan.angle
        elif kind is AssetKind.BACKGROUND:
            size, subject = self._page_size, "和紙の地紋"
        else:
            raise ValueError("描ける画像の種類は背景と挿絵だけです")
        prompt = f"{subject}を木版画風に描く。{NO_TEXT_INSTRUCTION}。"
        if feedback:
            prompt += "直す点: " + "／".join(feedback)
        image = GeneratedImage(_woodblock(prompt, size), prompt)
        return AgentResult(image, [_usage("illustrator", JobStep.ILLUSTRATING, image_count=1)])


def _woodblock(prompt: str, size: tuple[int, int]) -> bytes:
    seed = int.from_bytes(hashlib.sha256(prompt.encode("utf-8")).digest()[:8], "big")
    rng = random.Random(seed)  # noqa: S311 - 画像の模様を決めるだけ
    width, height = size
    image = Image.new("RGB", size, (236, 224, 196))
    draw = ImageDraw.Draw(image)
    for _ in range(12):
        x, y = rng.randrange(width), rng.randrange(height)
        radius = rng.randrange(max(2, min(size) // 12), max(3, min(size) // 4))
        shade = rng.randrange(40, 120)
        draw.ellipse(
            (x - radius, y - radius, x + radius, y + radius), outline=(shade,) * 3, width=3
        )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class FakeHistoricalReviewer(HistoricalReviewer):
    """原則合格. 「要修正」を含む出来事は、初回の考証だけ本文の修正を求める."""

    def __init__(self, clock: Clock | None = None) -> None:
        self._clock = clock or SystemClock()
        self._reviewed: set[str] = set()

    async def review(
        self,
        research: HistoricalResearch,
        written: WrittenArticle,
        illustration_png: bytes | None,
    ) -> AgentResult[ReviewResult]:
        name = research.official_name
        needs_revision = NEEDS_REVISION_TRIGGER in name and name not in self._reviewed
        self._reviewed.add(name)
        findings = (
            (
                Finding(
                    QualityItem.QA16_WRITING_STYLE,
                    ElementKind.BODY,
                    "本文の言い回しが当時の瓦版らしくありません",
                    fixable=True,
                ),
            )
            if needs_revision
            else ()
        )
        result = ReviewResult(
            mandatory_passed=dict.fromkeys(MANDATORY_ITEMS, True),
            scores={QualityItem.QA16_WRITING_STYLE: 40 if needs_revision else 85},
            findings=findings,
            reviewed_at=self._clock.now(),
        )
        return AgentResult(result, [_usage("historical_reviewer", JobStep.REVIEWING)])
