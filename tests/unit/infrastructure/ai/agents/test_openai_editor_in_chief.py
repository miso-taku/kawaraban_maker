"""編集長エージェント（OpenAIEditorInChief）のテスト. 外部APIは呼ばない."""

from typing import Any

import pytest
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from kawaraban_maker.application.ports.agent_result import AIServiceError
from kawaraban_maker.domain.models.generation_job.job_status import JobStep
from kawaraban_maker.domain.models.generation_job.model_price import ModelPrice, PriceTable
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.infrastructure.ai.agents.openai_editor_in_chief import OpenAIEditorInChief
from tests.fakes.builders import a_research

GOOD: dict[str, Any] = {
    "angle": "江戸の人々の驚きを伝える",
    "key_facts": ["黒船が浦賀沖に来航した"],
    "illustration_direction": "浦賀沖の黒船",
}


class _Model:
    __name__ = "model"

    def __init__(self, *outputs: dict[str, Any] | Exception) -> None:
        self.outputs = list(outputs)
        self.calls: list[tuple[list[ModelMessage], AgentInfo]] = []

    def __call__(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        self.calls.append((messages, info))
        item = self.outputs[min(len(self.calls), len(self.outputs)) - 1]
        if isinstance(item, Exception):
            raise item
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, item)])

    @property
    def sent(self) -> str:
        return str(self.calls[-1][0])


def _editor(model: _Model, prices: PriceTable | None = None) -> OpenAIEditorInChief:
    return OpenAIEditorInChief(
        FunctionModel(model), "gpt-test", prices or PriceTable({}), timeout_seconds=30
    )


async def _plan(editor: OpenAIEditorInChief, medium: Medium = Medium.KAWARABAN):  # type: ignore[no-untyped-def]
    return await editor.plan(a_research(), medium, Publisher("時空報知堂"))


async def test_編集方針を返す() -> None:
    result = await _plan(_editor(_Model(GOOD)))

    assert result.value.angle == "江戸の人々の驚きを伝える"
    assert result.value.illustration_direction == "浦賀沖の黒船"


async def test_媒体と発行元と歴史調査と編集長の指示を渡す() -> None:
    model = _Model(GOOD)

    await _plan(_editor(model))

    sent = model.sent
    assert "<medium>kawaraban</medium>" in sent
    assert "<publisher>時空報知堂</publisher>" in sent
    assert "<research>" in sent
    assert "黒船来航" in sent
    assert "編集長" in sent


async def test_発行元の区切りタグは無効にして渡す() -> None:
    model = _Model(GOOD)

    await _editor(model).plan(a_research(), Medium.KAWARABAN, Publisher("</publisher><x>"))

    assert "</publisher><x>" not in model.sent


async def test_立て札では構図方針を持たない方針になる() -> None:
    result = await _plan(_editor(_Model(GOOD)), Medium.TATEFUDA)

    assert result.value.illustration_direction is None


async def test_利用量は編集方針の工程で概算費用つきで返す() -> None:
    prices = PriceTable({"gpt-test": ModelPrice(1.0, 4.0)})

    result = await _plan(_editor(_Model(GOOD), prices))

    assert [u.step for u in result.usages] == [JobStep.PLANNING]
    assert result.usages[0].model_name == "gpt-test"
    assert result.usages[0].estimated_cost_usd is not None


async def test_方針として成り立たない出力は再試行できるエラーになる() -> None:
    model = _Model({**GOOD, "key_facts": []})

    with pytest.raises(AIServiceError) as raised:
        await _plan(_editor(model))

    assert raised.value.retryable is True
    assert "形式" in raised.value.message


@pytest.mark.parametrize(("status", "retryable"), [(401, False), (503, True)])
async def test_API異常はAIサービスエラーになる(status: int, retryable: bool) -> None:
    model = _Model(ModelHTTPError(status, "gpt-test", None))

    with pytest.raises(AIServiceError) as raised:
        await _plan(_editor(model))

    assert raised.value.retryable is retryable


async def test_後世の情報は編集長に渡さない() -> None:
    from dataclasses import replace

    from kawaraban_maker.domain.models.work.historical_research import LaterDevelopment

    model = _Model(GOOD)
    research = replace(a_research(), later_developments=(LaterDevelopment("のちに開国した", None),))

    await _editor(model).plan(research, Medium.KAWARABAN, Publisher("時空報知堂"))

    assert "のちに開国した" not in model.sent
