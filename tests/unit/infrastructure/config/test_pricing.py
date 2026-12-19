"""単価表（config/pricing.toml）の読み込みのテスト."""

from pathlib import Path

import pytest

from kawaraban_maker.infrastructure.config.pricing import DEFAULT_PRICING_PATH, load_price_table


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_モデルごとの単価を読み込む(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "p.toml",
        '[models."gpt-a"]\ninput_per_million = 0.4\noutput_per_million = 1.6\n\n'
        '[models."img"]\ninput_per_million = 0\noutput_per_million = 0\nper_image = 0.04\n',
    )

    table = load_price_table(path)

    assert table.prices["gpt-a"].input_per_million == 0.4
    assert table.prices["gpt-a"].per_image == 0.0
    assert table.prices["img"].per_image == 0.04


def test_ファイルがなければ空の単価表になる(tmp_path: Path) -> None:
    assert load_price_table(tmp_path / "missing.toml").prices == {}


def test_pathがNoneなら空の単価表になる() -> None:
    assert load_price_table(None).prices == {}


def test_modelsがなければ空の単価表になる(tmp_path: Path) -> None:
    assert load_price_table(_write(tmp_path / "p.toml", "# 空\n")).prices == {}


def test_負の単価はエラーになる(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "p.toml", '[models."gpt-a"]\ninput_per_million = -1\noutput_per_million = 1\n'
    )

    with pytest.raises(ValueError, match="gpt-a"):
        load_price_table(path)


def test_必須の単価がなければエラーになる(tmp_path: Path) -> None:
    path = _write(tmp_path / "p.toml", '[models."gpt-a"]\ninput_per_million = 1\n')

    with pytest.raises(ValueError, match="gpt-a"):
        load_price_table(path)


def test_リポジトリの単価表を読み込め既定のテキストモデルに単価がある() -> None:
    from kawaraban_maker.infrastructure.config.settings import load_settings

    table = load_price_table(DEFAULT_PRICING_PATH)
    models = load_settings(None, None).models

    assert table.has_price(models.history_researcher)
