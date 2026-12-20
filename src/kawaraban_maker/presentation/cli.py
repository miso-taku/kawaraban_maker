"""起動コマンド（kawaraban）.

uvicorn で API サーバーを 127.0.0.1 に起動する。待ち受けアドレスを変えるオプションは設けない。
"""

import argparse
import os
import sys
from collections.abc import MutableMapping, Sequence
from dataclasses import dataclass

import uvicorn

from kawaraban_maker.presentation.bootstrap.container import (
    ConfigurationError,
    load_server_address,
)

APP_FACTORY = "kawaraban_maker.presentation.bootstrap.container:create_default_app"
MIN_PORT = 1
MAX_PORT = 65535
CONFIG_ERROR_EXIT_CODE = 2


@dataclass(frozen=True)
class CliOptions:
    """コマンドライン引数."""

    port: int | None
    reload: bool
    fake_ai: bool


def _port(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"ポートは整数で指定してください: {value}") from exc
    if not MIN_PORT <= port <= MAX_PORT:
        raise argparse.ArgumentTypeError(f"ポートは{MIN_PORT}〜{MAX_PORT}で指定してください")
    return port


def parse_args(argv: Sequence[str] | None = None) -> CliOptions:
    """引数を解釈する. 不正な値の場合は SystemExit."""
    parser = argparse.ArgumentParser(prog="kawaraban", description="時空報知堂を起動します")
    parser.add_argument("--port", type=_port, default=None, help="待ち受けポート（既定: 8000）")
    parser.add_argument("--reload", action="store_true", help="コード変更時に自動で再起動する")
    parser.add_argument("--fake-ai", action="store_true", help="AIを呼ばず決まった応答で動かす")
    args = parser.parse_args(argv)
    return CliOptions(port=args.port, reload=args.reload, fake_ai=args.fake_ai)


def event_loop_for(platform: str) -> str:
    """uvicornのイベントループの指定.

    Windowsで --reload を使うと、uvicornはサブプロセスを扱えないループ（Selector）を選び、
    組版のブラウザ（Playwright）を起動できない。"none" にして標準のループ（Proactor）を使う。
    """
    return "none" if platform == "win32" else "auto"


EVENT_LOOP = event_loop_for(sys.platform)


def apply_to_environment(options: CliOptions, environ: MutableMapping[str, str]) -> None:
    """引数を環境変数に反映する. --reload の子プロセスに設定を引き継ぐため."""
    if options.port is not None:
        environ["KAWARABAN_PORT"] = str(options.port)
    if options.fake_ai:
        environ["KAWARABAN_FAKE_AI"] = "true"


def main(argv: Sequence[str] | None = None) -> None:
    """kawaraban コマンドのエントリーポイント."""
    options = parse_args(argv)
    apply_to_environment(options, os.environ)
    try:
        host, port = load_server_address()
    except ConfigurationError as exc:
        print(
            f"設定が正しくありません（.env・環境変数・config/default.toml）:\n{exc}",
            file=sys.stderr,
        )
        raise SystemExit(CONFIG_ERROR_EXIT_CODE) from exc
    uvicorn.run(
        APP_FACTORY,
        factory=True,
        host=host,
        port=port,
        reload=options.reload,
        loop=EVENT_LOOP,
    )
