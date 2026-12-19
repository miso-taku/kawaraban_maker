"""アプリ設定の読み込み.

読み込みの優先順位:
    - APIキー・データ保存先・ポート・フェイクAIモード: 環境変数 > .env > 既定値
    - 生成設定・キャンバス・モデル名・AI呼び出し: config/default.toml > 既定値
"""

import tomllib
from pathlib import Path
from typing import Any

from pydantic import AliasChoices, BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

LOOPBACK_HOST = "127.0.0.1"
DEFAULT_CONFIG_PATH = Path("config/default.toml")
DEFAULT_ENV_FILE = Path(".env")


class GenerationConfig(BaseModel):
    """生成に関する設定（考証のしきい値・自動修正の上限）."""

    review_score_threshold: int = Field(default=60, ge=0, le=100)
    max_revisions: int = Field(default=3, ge=0)


class ModelsConfig(BaseModel):
    """役割ごとの使用モデル名. 生成設定に記録される."""

    history_researcher: str = Field(default="gpt-4.1-mini", pattern=r"\S")
    editor_in_chief: str = Field(default="gpt-4.1-mini", pattern=r"\S")
    reporter: str = Field(default="gpt-4.1", pattern=r"\S")
    illustrator: str = Field(default="gpt-image-1", pattern=r"\S")
    illustrator_prompt: str = Field(
        default="gpt-4.1-mini", pattern=r"\S"
    )  # 画像生成指示を書くモデル
    historical_reviewer: str = Field(default="gpt-4.1", pattern=r"\S")

    def as_mapping(self) -> dict[str, str]:
        """役割名 → モデル名."""
        return self.model_dump(exclude={"illustrator_prompt"})


class AiConfig(BaseModel):
    """AIサービス呼び出しの設定."""

    timeout_seconds: float = Field(default=120, gt=0)
    max_retries: int = Field(default=2, ge=0)


class CanvasConfig(BaseModel):
    """紙面の画像サイズ."""

    width: int = Field(default=1536, gt=0)
    height: int = Field(default=2048, gt=0)


class Settings(BaseSettings):
    """アプリ全体の設定."""

    model_config = SettingsConfigDict(
        env_prefix="KAWARABAN_",
        env_file=None,
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        populate_by_name=True,
    )

    openai_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("OPENAI_API_KEY", "openai_api_key")
    )
    data_dir: Path = Path("data")
    port: int = Field(default=8000, ge=1, le=65535)
    fake_ai: bool = False
    generation: GenerationConfig = Field(default_factory=GenerationConfig)
    canvas: CanvasConfig = Field(default_factory=CanvasConfig)
    models: ModelsConfig = Field(default_factory=ModelsConfig)
    ai: AiConfig = Field(default_factory=AiConfig)

    @property
    def database_path(self) -> Path:
        """SQLiteのDBファイル."""
        return self.data_dir / "kawaraban.sqlite3"

    @property
    def assets_dir(self) -> Path:
        """画像素材の保存先."""
        return self.data_dir / "assets"

    @property
    def backups_dir(self) -> Path:
        """DBバックアップの保存先."""
        return self.data_dir / "backups"

    @property
    def host(self) -> str:
        """待ち受けアドレス. 外部公開を防ぐため常にループバックで、変更できない."""
        return LOOPBACK_HOST


def _read_toml(config_path: Path | None) -> dict[str, Any]:
    if config_path is None or not config_path.exists():
        return {}
    return tomllib.loads(config_path.read_text(encoding="utf-8"))


def load_settings(
    config_path: Path | None = DEFAULT_CONFIG_PATH,
    env_file: Path | None = DEFAULT_ENV_FILE,
) -> Settings:
    """設定ファイル・.env・環境変数から設定を読み込む.

    Args:
        config_path: アプリ設定のTOMLファイル。存在しなければ既定値を使う。
        env_file: .env ファイル。存在しなければ環境変数のみを使う。

    Raises:
        pydantic.ValidationError: 設定値が不正な場合。
    """
    file_values = _read_toml(config_path)
    dotenv = env_file if env_file is not None and env_file.exists() else None
    return Settings(
        _env_file=dotenv,
        generation=GenerationConfig.model_validate(file_values.get("generation", {})),
        canvas=CanvasConfig.model_validate(file_values.get("canvas", {})),
        models=ModelsConfig.model_validate(file_values.get("models", {})),
        ai=AiConfig.model_validate(file_values.get("ai", {})),
    )
