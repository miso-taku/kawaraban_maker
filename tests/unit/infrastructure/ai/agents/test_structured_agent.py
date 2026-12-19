"""StructuredAgent（構造化出力エージェントの共通部品）のテスト."""

from typing import Any

import pytest
from pydantic import BaseModel
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from kawaraban_maker.application.ports.agent_result import AIServiceError
from kawaraban_maker.domain.exceptions import DomainError
from kawaraban_maker.infrastructure.ai.agents.structured_agent import StructuredAgent


class _Out(BaseModel):
    value: int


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


def _agent(model: _Model) -> StructuredAgent[_Out]:
    return StructuredAgent(FunctionModel(model), _Out, "あなたは試験用です", timeout_seconds=15)


async def test_出力と利用量を返す() -> None:
    output, usage = await _agent(_Model({"value": 3})).run("依頼")

    assert output.value == 3
    assert usage.input_tokens > 0
    assert usage.output_tokens > 0


async def test_指示と依頼とタイムアウトを渡す() -> None:
    model = _Model({"value": 1})

    await _agent(model).run("依頼です")

    messages, info = model.calls[0]
    assert "あなたは試験用です" in str(messages)
    assert "依頼です" in str(messages)
    assert info.model_settings is not None
    assert info.model_settings.get("timeout") == 15


async def test_検証に失敗したら1回だけ再要求する() -> None:
    model = _Model({"value": "x"}, {"value": 2})

    output, _ = await _agent(model).run("依頼")

    assert output.value == 2
    assert len(model.calls) == 2


async def test_再要求しても失敗すれば再試行できるエラーになる() -> None:
    model = _Model({"value": "x"})

    with pytest.raises(AIServiceError) as raised:
        await _agent(model).run("依頼")

    assert raised.value.retryable is True
    assert len(model.calls) == 2


@pytest.mark.parametrize(("status", "retryable"), [(401, False), (503, True)])
async def test_API異常は再試行の可否つきで分類する(status: int, retryable: bool) -> None:
    model = _Model(ModelHTTPError(status, "m", None))

    with pytest.raises(AIServiceError) as raised:
        await _agent(model).run("依頼")

    assert raised.value.retryable is retryable


async def test_ドメイン例外は分類せずそのまま通す() -> None:
    model = _Model(DomainError("そのまま"))

    with pytest.raises(DomainError):
        await _agent(model).run("依頼")


async def test_画像つきの依頼を画像として渡す() -> None:
    from pydantic_ai.messages import BinaryContent

    model = _Model({"value": 1})
    image = BinaryContent(data=b"\x89PNG-test", media_type="image/png")

    await _agent(model).run(["画像を見てください", image])

    assert "BinaryContent" in str(model.calls[-1][0])
