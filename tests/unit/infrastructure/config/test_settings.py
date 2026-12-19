"""Settings（設定読み込み）のテスト."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from kawaraban_maker.infrastructure.config.settings import Settings, load_settings

_ENV_NAMES = (
    "OPENAI_API_KEY",
    "KAWARABAN_DATA_DIR",
    "KAWARABAN_PORT",
    "KAWARABAN_FAKE_AI",
)


@pytest.fixture(autouse=True)
def clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


class TestLoadSettingsDefaults:
    def test_envファイルもtomlもない場合既定値になる(self, tmp_path: Path) -> None:
        settings = load_settings(
            config_path=tmp_path / "missing.toml", env_file=tmp_path / "missing.env"
        )

        assert settings.openai_api_key is None
        assert settings.data_dir == Path("data")
        assert settings.port == 8000
        assert settings.fake_ai is False
        assert settings.generation.review_score_threshold == 60
        assert settings.generation.max_revisions == 3
        assert settings.canvas.width == 1536
        assert settings.canvas.height == 2048

    def test_hostは常に127_0_0_1になる(self) -> None:
        settings = load_settings(config_path=None, env_file=None)

        assert settings.host == "127.0.0.1"


class TestLoadSettingsFromEnvironment:
    def test_環境変数で各値を上書きできる(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-environment-key")
        monkeypatch.setenv("KAWARABAN_DATA_DIR", str(tmp_path / "store"))
        monkeypatch.setenv("KAWARABAN_PORT", "8123")
        monkeypatch.setenv("KAWARABAN_FAKE_AI", "true")

        settings = load_settings(config_path=None, env_file=None)

        assert settings.openai_api_key is not None
        assert settings.openai_api_key.get_secret_value() == "sk-test-environment-key"
        assert settings.data_dir == tmp_path / "store"
        assert settings.port == 8123
        assert settings.fake_ai is True

    def test_envファイルから値を読み込める(self, tmp_path: Path) -> None:
        env_file = _write(
            tmp_path / ".env", "OPENAI_API_KEY=sk-test-dotenv-key\nKAWARABAN_PORT=9001\n"
        )

        settings = load_settings(config_path=None, env_file=env_file)

        assert settings.openai_api_key is not None
        assert settings.openai_api_key.get_secret_value() == "sk-test-dotenv-key"
        assert settings.port == 9001

    def test_envファイルの空の値は既定値として扱う(self, tmp_path: Path) -> None:
        env_file = _write(
            tmp_path / ".env",
            "OPENAI_API_KEY=\nKAWARABAN_DATA_DIR=\nKAWARABAN_PORT=\nKAWARABAN_FAKE_AI=\n",
        )

        settings = load_settings(config_path=None, env_file=env_file)

        assert settings.openai_api_key is None
        assert settings.data_dir == Path("data")
        assert settings.port == 8000
        assert settings.fake_ai is False

    def test_リポジトリのenv_exampleをそのまま使える(self) -> None:
        repo_root = Path(__file__).resolve().parents[4]

        settings = load_settings(config_path=None, env_file=repo_root / ".env.example")

        assert settings.port == 8000

    def test_環境変数はenvファイルより優先される(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        env_file = _write(tmp_path / ".env", "KAWARABAN_PORT=9001\n")
        monkeypatch.setenv("KAWARABAN_PORT", "9002")

        settings = load_settings(config_path=None, env_file=env_file)

        assert settings.port == 9002

    @pytest.mark.parametrize("port", ["0", "65536"])
    def test_ポートが範囲外の場合エラーになる(
        self, port: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("KAWARABAN_PORT", port)

        with pytest.raises(ValidationError):
            load_settings(config_path=None, env_file=None)

    @pytest.mark.parametrize("port", ["1", "65535"])
    def test_ポートが境界値の場合受け付ける(
        self, port: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("KAWARABAN_PORT", port)

        settings = load_settings(config_path=None, env_file=None)

        assert settings.port == int(port)


class TestLoadSettingsFromToml:
    def test_tomlの値を読み込める(self, tmp_path: Path) -> None:
        config = _write(
            tmp_path / "default.toml",
            "[generation]\nreview_score_threshold = 70\nmax_revisions = 2\n"
            "[canvas]\nwidth = 1024\nheight = 1366\n",
        )

        settings = load_settings(config_path=config, env_file=None)

        assert settings.generation.review_score_threshold == 70
        assert settings.generation.max_revisions == 2
        assert settings.canvas.width == 1024
        assert settings.canvas.height == 1366

    def test_tomlに一部の項目しかない場合残りは既定値になる(self, tmp_path: Path) -> None:
        config = _write(tmp_path / "default.toml", "[generation]\nmax_revisions = 1\n")

        settings = load_settings(config_path=config, env_file=None)

        assert settings.generation.max_revisions == 1
        assert settings.generation.review_score_threshold == 60
        assert settings.canvas.width == 1536

    @pytest.mark.parametrize("threshold", [-1, 101])
    def test_しきい値が範囲外の場合エラーになる(self, threshold: int, tmp_path: Path) -> None:
        config = _write(
            tmp_path / "default.toml", f"[generation]\nreview_score_threshold = {threshold}\n"
        )

        with pytest.raises(ValidationError):
            load_settings(config_path=config, env_file=None)

    def test_リポジトリのdefault_tomlを読み込める(self) -> None:
        repo_root = Path(__file__).resolve().parents[4]

        settings = load_settings(config_path=repo_root / "config" / "default.toml", env_file=None)

        assert settings.generation.review_score_threshold == 60
        assert settings.generation.max_revisions == 3
        assert (settings.canvas.width, settings.canvas.height) == (1536, 2048)


class TestSecretHandling:
    def test_設定の文字列表現にapiキーが含まれない(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-very-secret-value")

        settings = load_settings(config_path=None, env_file=None)

        assert "sk-test-very-secret-value" not in repr(settings)
        assert "sk-test-very-secret-value" not in str(settings)

    def test_hostはフィールドではなく上書きできない(self) -> None:
        assert "host" not in Settings.model_fields


class TestDataPaths:
    def test_DBと画像素材とバックアップはデータディレクトリの下に置く(self) -> None:
        settings = Settings(data_dir=Path("store"))

        assert settings.database_path == Path("store") / "kawaraban.sqlite3"
        assert settings.assets_dir == Path("store") / "assets"
        assert settings.backups_dir == Path("store") / "backups"


class TestModelsAndAiConfig:
    def test_役割ごとのモデル名の既定値を持つ(self) -> None:
        settings = load_settings(config_path=None, env_file=None)

        assert set(settings.models.as_mapping()) == {
            "history_researcher",
            "editor_in_chief",
            "reporter",
            "illustrator",
            "historical_reviewer",
        }
        assert all(name.strip() for name in settings.models.as_mapping().values())

    def test_tomlでモデル名を役割ごとに指定できる(self, tmp_path: Path) -> None:
        config = _write(tmp_path / "c.toml", '[models]\nhistory_researcher = "my-model"\n')

        settings = load_settings(config_path=config, env_file=None)

        assert settings.models.history_researcher == "my-model"
        assert settings.models.reporter == load_settings(None, None).models.reporter

    def test_空のモデル名はエラーになる(self, tmp_path: Path) -> None:
        config = _write(tmp_path / "c.toml", '[models]\nreporter = " "\n')

        with pytest.raises(ValidationError):
            load_settings(config_path=config, env_file=None)

    def test_AI呼び出しの既定値はタイムアウト120秒と再試行2回(self) -> None:
        settings = load_settings(config_path=None, env_file=None)

        assert settings.ai.timeout_seconds == 120
        assert settings.ai.max_retries == 2

    def test_tomlでタイムアウトと再試行回数を指定できる(self, tmp_path: Path) -> None:
        config = _write(tmp_path / "c.toml", "[ai]\ntimeout_seconds = 30\nmax_retries = 0\n")

        settings = load_settings(config_path=config, env_file=None)

        assert (settings.ai.timeout_seconds, settings.ai.max_retries) == (30, 0)

    @pytest.mark.parametrize("body", ["timeout_seconds = 0", "max_retries = -1"])
    def test_AI呼び出しの設定が範囲外の場合エラーになる(self, body: str, tmp_path: Path) -> None:
        config = _write(tmp_path / "c.toml", f"[ai]\n{body}\n")

        with pytest.raises(ValidationError):
            load_settings(config_path=config, env_file=None)


def test_画像生成指示の作成モデルは役割のモデル名に含めない() -> None:
    models = load_settings(config_path=None, env_file=None).models

    assert models.illustrator_prompt.strip()
    assert "illustrator_prompt" not in models.as_mapping()
