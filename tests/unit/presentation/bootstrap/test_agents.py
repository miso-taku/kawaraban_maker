"""AIエージェントの組み立て（フェイク / OpenAI / 未設定）のテスト."""

from pydantic import SecretStr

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
    FakeHistoryResearcher,
)
from kawaraban_maker.infrastructure.ai.unconfigured import (
    UnconfiguredEditorInChief,
    UnconfiguredHistoricalReviewer,
    UnconfiguredHistoryResearcher,
    UnconfiguredIllustrator,
    UnconfiguredReporter,
)
from kawaraban_maker.infrastructure.config.settings import Settings
from kawaraban_maker.presentation.bootstrap.agents import build_agents
from tests.fakes.fake_clock import FakeClock

ROLES = {"history_researcher", "editor_in_chief", "reporter", "illustrator", "historical_reviewer"}


def _settings(**values: object) -> Settings:
    return Settings(**values)  # type: ignore[arg-type]


def _build(settings: Settings):  # type: ignore[no-untyped-def]
    return build_agents(settings, FakeClock(), PriceTable({}))


class TestFakeAi:
    def test_フェイクAIならフェイクのエージェントとモデル名を使う(self) -> None:
        agents = _build(_settings(fake_ai=True))

        assert isinstance(agents.history_researcher, FakeHistoryResearcher)
        assert isinstance(agents.editor_in_chief, FakeEditorInChief)
        assert agents.model_names == FAKE_MODEL_NAMES
        assert agents.prompt_versions == FAKE_PROMPT_VERSIONS

    def test_APIキーがあってもフェイクAIを優先する(self) -> None:
        agents = _build(_settings(fake_ai=True, openai_api_key=SecretStr("sk-test")))

        assert isinstance(agents.history_researcher, FakeHistoryResearcher)


class TestUnconfigured:
    def test_キーがなければすべて未設定のエージェントになる(self) -> None:
        agents = _build(_settings())

        assert isinstance(agents.history_researcher, UnconfiguredHistoryResearcher)
        assert isinstance(agents.editor_in_chief, UnconfiguredEditorInChief)
        assert isinstance(agents.reporter, UnconfiguredReporter)
        assert isinstance(agents.illustrator, UnconfiguredIllustrator)
        assert isinstance(agents.historical_reviewer, UnconfiguredHistoricalReviewer)
        assert set(agents.model_names.values()) == {"unconfigured"}
        assert set(agents.model_names) == ROLES
        assert set(agents.prompt_versions) == ROLES


class TestOpenAi:
    def test_キーがあれば歴史調査はOpenAIの実装になる(self) -> None:
        agents = _build(_settings(openai_api_key=SecretStr("sk-test")))

        assert isinstance(agents.history_researcher, OpenAIHistoryResearcher)

    def test_編集長と記者もOpenAIの実装になる(self) -> None:
        agents = _build(_settings(openai_api_key=SecretStr("sk-test")))

        assert isinstance(agents.editor_in_chief, OpenAIEditorInChief)
        assert isinstance(agents.reporter, OpenAIReporter)

    def test_絵師もOpenAIの実装になる(self) -> None:
        agents = _build(_settings(openai_api_key=SecretStr("sk-test")))

        assert isinstance(agents.illustrator, OpenAIIllustrator)

    def test_歴史考証もOpenAIの実装になる(self) -> None:
        agents = _build(_settings(openai_api_key=SecretStr("sk-test")))

        assert isinstance(agents.historical_reviewer, OpenAIHistoricalReviewer)

    def test_実装済みの役割のモデル名とプロンプトの版を設定から記録する(self) -> None:
        settings = _settings(openai_api_key=SecretStr("sk-test"))
        settings.models.history_researcher = "my-model"

        agents = _build(settings)

        assert agents.model_names["history_researcher"] == "my-model"
        assert agents.model_names["editor_in_chief"] == settings.models.editor_in_chief
        assert agents.model_names["reporter"] == settings.models.reporter
        assert agents.model_names["illustrator"] == settings.models.illustrator
        assert agents.model_names["historical_reviewer"] == settings.models.historical_reviewer
        for role in ROLES:
            assert agents.prompt_versions[role] == "v1"
        assert set(agents.model_names) == ROLES
