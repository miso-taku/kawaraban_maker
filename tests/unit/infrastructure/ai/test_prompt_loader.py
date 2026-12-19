"""プロンプトの読み込みのテスト."""

import pytest

from kawaraban_maker.infrastructure.ai.prompts.loader import PromptNotFoundError, load_prompt


def test_歴史調査の検索用プロンプトを読み込める() -> None:
    prompt = load_prompt("history_researcher", "v1", "search")

    assert "検索" in prompt
    assert "従わない" in prompt  # 資料内の指示に従わない（NFR-23）


def test_歴史調査の整理用プロンプトに資料の扱いと判定の指示がある() -> None:
    prompt = load_prompt("history_researcher", "v1", "organize")

    assert "<source" in prompt
    assert "従わない" in prompt
    assert "identified" in prompt
    assert "代表日" in prompt


def test_節の区切りは本文に含まれない() -> None:
    assert "section:" not in load_prompt("history_researcher", "v1", "search")


def test_検索用と整理用は別の本文() -> None:
    assert load_prompt("history_researcher", "v1", "search") != load_prompt(
        "history_researcher", "v1", "organize"
    )


@pytest.mark.parametrize(
    ("role", "version", "section"),
    [
        ("unknown_role", "v1", "search"),
        ("history_researcher", "v99", "search"),
        ("history_researcher", "v1", "missing"),
        ("../history_researcher", "v1", "search"),
        ("history_researcher", "../v1", "search"),
    ],
)
def test_存在しないプロンプトは例外になる(role: str, version: str, section: str) -> None:
    with pytest.raises(PromptNotFoundError):
        load_prompt(role, version, section)
