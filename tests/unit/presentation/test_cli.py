"""起動コマンド（kawaraban）のテスト."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from kawaraban_maker.presentation import cli
from kawaraban_maker.presentation.cli import CliOptions, apply_to_environment, parse_args

APP_FACTORY = "kawaraban_maker.presentation.bootstrap.container:create_default_app"


class TestParseArgs:
    def test_引数なしの場合既定値になる(self) -> None:
        assert parse_args([]) == CliOptions(port=None, reload=False, fake_ai=False)

    def test_各オプションを解釈できる(self) -> None:
        options = parse_args(["--port", "9000", "--reload", "--fake-ai"])

        assert options == CliOptions(port=9000, reload=True, fake_ai=True)

    @pytest.mark.parametrize("port", ["1", "65535"])
    def test_ポートの境界値を受け付ける(self, port: str) -> None:
        assert parse_args(["--port", port]).port == int(port)

    @pytest.mark.parametrize("port", ["0", "65536", "abc"])
    def test_不正なポートの場合エラー終了する(self, port: str) -> None:
        with pytest.raises(SystemExit):
            parse_args(["--port", port])

    def test_hostオプションは受け付けない(self) -> None:
        with pytest.raises(SystemExit):
            parse_args(["--host", "0.0.0.0"])


class TestApplyToEnvironment:
    def test_ポートとフェイクaiを環境変数に反映する(self) -> None:
        environ: dict[str, str] = {}

        apply_to_environment(CliOptions(port=9000, reload=False, fake_ai=True), environ)

        assert environ == {"KAWARABAN_PORT": "9000", "KAWARABAN_FAKE_AI": "true"}

    def test_指定がない場合環境変数を変えない(self) -> None:
        environ = {"KAWARABAN_PORT": "8001"}

        apply_to_environment(CliOptions(port=None, reload=True, fake_ai=False), environ)

        assert environ == {"KAWARABAN_PORT": "8001"}


class TestMain:
    @pytest.fixture(autouse=True)
    def isolate_env(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        # main は os.environ を書き換える。setenv で元の状態を記録してから消し、終了時に戻す
        for name in ("KAWARABAN_PORT", "KAWARABAN_FAKE_AI"):
            monkeypatch.setenv(name, "")
            monkeypatch.delenv(name)
        monkeypatch.chdir(tmp_path)

    def test_設定が不正な場合メッセージを表示して終了コード2で終わる(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setenv("KAWARABAN_PORT", "abc")

        with patch("uvicorn.run", autospec=True) as run, pytest.raises(SystemExit) as exc_info:
            cli.main([])

        assert exc_info.value.code == 2
        assert "設定" in capsys.readouterr().err
        run.assert_not_called()

    def test_127_0_0_1と既定ポートでuvicornを起動する(self) -> None:
        with patch("uvicorn.run", autospec=True) as run:
            cli.main([])

        run.assert_called_once_with(
            APP_FACTORY,
            factory=True,
            host="127.0.0.1",
            port=8000,
            reload=False,
            loop=cli.EVENT_LOOP,
        )

    def test_指定したポートとreloadで起動し設定を環境変数で引き継ぐ(self) -> None:
        with patch("uvicorn.run", autospec=True) as run:
            cli.main(["--port", "9100", "--reload", "--fake-ai"])

        run.assert_called_once_with(
            APP_FACTORY, factory=True, host="127.0.0.1", port=9100, reload=True, loop=cli.EVENT_LOOP
        )
        assert os.environ["KAWARABAN_PORT"] == "9100"
        assert os.environ["KAWARABAN_FAKE_AI"] == "true"

    @pytest.mark.parametrize(("platform", "loop"), [("win32", "none"), ("linux", "auto")])
    def test_Windowsでは既定のイベントループを使う(self, platform: str, loop: str) -> None:
        # reload時のuvicornは、Windowsでサブプロセス非対応のループを選ぶ。組版のブラウザ起動に必要
        assert cli.event_loop_for(platform) == loop
