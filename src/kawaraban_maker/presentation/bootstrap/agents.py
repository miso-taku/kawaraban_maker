"""AIエージェントの組み立て（Composition Root の一部）.

- フェイクAI（`KAWARABAN_FAKE_AI=true`）: 外部APIを呼ばない決定的な5役。APIキーがあっても優先する。
- OpenAI: APIキーがあれば、5役（R-11〜R-14）はすべてOpenAIの実装を使う。
  キーがなければ、各役は未設定のまま（呼ぶと失敗する）。
- どちらでもなければ、すべて未設定。
"""

from dataclasses import dataclass

from openai import AsyncOpenAI
from pydantic_ai.models.openai import OpenAIResponsesModel
from pydantic_ai.providers.openai import OpenAIProvider

from kawaraban_maker.application.ports.clock import Clock
from kawaraban_maker.application.ports.editor_in_chief import EditorInChief
from kawaraban_maker.application.ports.historical_reviewer import HistoricalReviewer
from kawaraban_maker.application.ports.history_researcher import HistoryResearcher
from kawaraban_maker.application.ports.illustrator import Illustrator
from kawaraban_maker.application.ports.reporter import Reporter
from kawaraban_maker.domain.models.generation_job.model_price import PriceTable
from kawaraban_maker.infrastructure.ai.agents.openai_editor_in_chief import OpenAIEditorInChief
from kawaraban_maker.infrastructure.ai.agents.openai_historical_reviewer import (
    OpenAIHistoricalReviewer,
)
from kawaraban_maker.infrastructure.ai.agents.openai_history_researcher import (
    OpenAIHistoryResearcher,
)
from kawaraban_maker.infrastructure.ai.agents.openai_illustrator import OpenAIIllustrator
from kawaraban_maker.infrastructure.ai.agents.openai_reporter import OpenAIReporter
from kawaraban_maker.infrastructure.ai.fake.fake_agents import (
    FAKE_MODEL_NAMES,
    FAKE_PROMPT_VERSIONS,
    FakeEditorInChief,
    FakeHistoricalReviewer,
    FakeHistoryResearcher,
    FakeIllustrator,
    FakeReporter,
)
from kawaraban_maker.infrastructure.ai.image_generation import OpenAIImageGenerator
from kawaraban_maker.infrastructure.ai.unconfigured import (
    UnconfiguredEditorInChief,
    UnconfiguredHistoricalReviewer,
    UnconfiguredHistoryResearcher,
    UnconfiguredIllustrator,
    UnconfiguredReporter,
)
from kawaraban_maker.infrastructure.ai.web_search import PydanticAIWebSearcher
from kawaraban_maker.infrastructure.config.settings import Settings

UNCONFIGURED_MODEL_NAMES = dict.fromkeys(FAKE_MODEL_NAMES, "unconfigured")
UNCONFIGURED_PROMPT_VERSIONS = dict.fromkeys(FAKE_PROMPT_VERSIONS, "unconfigured")
PROMPT_VERSION = "v1"  # 実装済みの役のプロンプトの版


@dataclass(frozen=True)
class AgentSet:
    """5役のエージェントと、生成設定に記録する役割ごとのモデル名・プロンプトの版."""

    history_researcher: HistoryResearcher
    editor_in_chief: EditorInChief
    reporter: Reporter
    illustrator: Illustrator
    historical_reviewer: HistoricalReviewer
    model_names: dict[str, str]
    prompt_versions: dict[str, str]


def build_agents(settings: Settings, clock: Clock, prices: PriceTable) -> AgentSet:
    """設定からエージェントを組み立てる."""
    if settings.fake_ai:
        return AgentSet(
            FakeHistoryResearcher(clock),
            FakeEditorInChief(),
            FakeReporter(),
            FakeIllustrator((settings.canvas.width, settings.canvas.height)),
            FakeHistoricalReviewer(clock),
            dict(FAKE_MODEL_NAMES),
            dict(FAKE_PROMPT_VERSIONS),
        )
    model_names = dict(UNCONFIGURED_MODEL_NAMES)
    prompt_versions = dict(UNCONFIGURED_PROMPT_VERSIONS)
    researcher: HistoryResearcher = UnconfiguredHistoryResearcher()
    editor: EditorInChief = UnconfiguredEditorInChief()
    reporter: Reporter = UnconfiguredReporter()
    illustrator: Illustrator = UnconfiguredIllustrator()
    reviewer: HistoricalReviewer = UnconfiguredHistoricalReviewer()
    if settings.openai_api_key is not None:
        client = AsyncOpenAI(
            api_key=settings.openai_api_key.get_secret_value(),
            timeout=settings.ai.timeout_seconds,
            max_retries=settings.ai.max_retries,
        )
        models = settings.models
        timeout = settings.ai.timeout_seconds
        researcher = _openai_history_researcher(client, settings, clock, prices)
        editor = OpenAIEditorInChief(
            _model(client, models.editor_in_chief), models.editor_in_chief, prices, timeout
        )
        reporter = OpenAIReporter(_model(client, models.reporter), models.reporter, prices, timeout)
        illustrator = OpenAIIllustrator(
            _model(client, models.illustrator_prompt),
            models.illustrator_prompt,
            OpenAIImageGenerator(client, models.illustrator, timeout),
            models.illustrator,
            prices,
            (settings.canvas.width, settings.canvas.height),
            timeout,
        )
        reviewer = OpenAIHistoricalReviewer(
            _model(client, models.historical_reviewer),
            models.historical_reviewer,
            prices,
            clock,
            timeout,
        )
        for role in (
            "history_researcher",
            "editor_in_chief",
            "reporter",
            "illustrator",
            "historical_reviewer",
        ):
            model_names[role] = getattr(models, role)
            prompt_versions[role] = PROMPT_VERSION
    return AgentSet(
        researcher,
        editor,
        reporter,
        illustrator,
        reviewer,
        model_names,
        prompt_versions,
    )


def _model(client: AsyncOpenAI, name: str) -> OpenAIResponsesModel:
    return OpenAIResponsesModel(name, provider=OpenAIProvider(openai_client=client))


def _openai_history_researcher(
    client: AsyncOpenAI, settings: Settings, clock: Clock, prices: PriceTable
) -> OpenAIHistoryResearcher:
    model_name = settings.models.history_researcher
    model = _model(client, model_name)
    return OpenAIHistoryResearcher(
        searcher=PydanticAIWebSearcher(model, settings.ai.timeout_seconds, PROMPT_VERSION),
        model=model,
        model_name=model_name,
        prices=prices,
        clock=clock,
        timeout_seconds=settings.ai.timeout_seconds,
        prompt_version=PROMPT_VERSION,
    )
