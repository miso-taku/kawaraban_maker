"""生成設定のテスト."""

import copy

import pytest

from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.generation_settings import GenerationSettings
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from tests.fakes.builders import a_settings


def _settings(**overrides: object) -> GenerationSettings:
    values: dict[str, object] = {
        "event_query": EventQuery("黒船来航"),
        "medium": Medium.KAWARABAN,
        "publisher": Publisher.default(),
        "additional_instruction": None,
        "model_names": {"reporter": "model-a"},
        "prompt_versions": {"reporter": "v1"},
    }
    values.update(overrides)
    return GenerationSettings(**values)  # type: ignore[arg-type]


def test_役割ごとのモデル名とプロンプトのバージョンを保持する() -> None:
    settings = _settings()

    assert settings.model_names["reporter"] == "model-a"
    assert settings.prompt_versions["reporter"] == "v1"


def test_元の辞書を変更しても設定は変わらない() -> None:
    model_names = {"reporter": "model-a"}
    settings = _settings(model_names=model_names)

    model_names["reporter"] = "changed"

    assert settings.model_names["reporter"] == "model-a"


def test_設定のマッピングは変更できない() -> None:
    settings = _settings()

    with pytest.raises(TypeError):
        settings.model_names["reporter"] = "changed"  # type: ignore[index]


@pytest.mark.parametrize("instruction", ["", "   "])
def test_空白のみの追加指示はNoneとして扱う(instruction: str) -> None:
    assert _settings(additional_instruction=instruction).additional_instruction is None


def test_追加指示は前後の空白を除いて保持する() -> None:
    assert _settings(additional_instruction=" 庶民の驚きを強調 ").additional_instruction == (
        "庶民の驚きを強調"
    )


def test_追加指示だけを差し替えた設定を作れる() -> None:
    settings = _settings(additional_instruction="元の指示")

    replaced = settings.with_instruction("新しい指示")

    assert replaced.additional_instruction == "新しい指示"
    assert replaced.model_names == settings.model_names
    assert settings.additional_instruction == "元の指示"


def test_同じ内容の設定は等しくハッシュも一致する() -> None:
    first = a_settings(instruction="指示")
    second = a_settings(instruction="指示")

    assert first == second
    assert hash(first) == hash(second)
    assert first != a_settings(instruction="別の指示")


def test_設定はdeepcopyできる() -> None:
    settings = a_settings()

    assert copy.deepcopy(settings) == settings
