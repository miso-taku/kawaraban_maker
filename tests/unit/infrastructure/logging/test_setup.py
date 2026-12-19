"""ログ設定とAPIキーの伏せ字のテスト."""

import logging
import sys
from pathlib import Path

import pytest

from kawaraban_maker.infrastructure.logging.setup import (
    SecretMaskingFormatter,
    configure_logging,
)

_KEY = "sk-proj-AbCdEf0123456789xyz"


def _format(record: logging.LogRecord) -> str:
    return SecretMaskingFormatter("%(name)s %(message)s").format(record)


def _record(msg: str, args: tuple[object, ...] = ()) -> logging.LogRecord:
    return logging.LogRecord("kawaraban_maker.test", logging.INFO, __file__, 1, msg, args, None)


class TestSecretMaskingFormatter:
    def test_メッセージ中のapiキーが伏せ字になる(self) -> None:
        output = _format(_record(f"key={_KEY}"))

        assert _KEY not in output
        assert "sk-***" in output

    def test_引数で渡したapiキーが伏せ字になる(self) -> None:
        output = _format(_record("key=%s", (_KEY,)))

        assert _KEY not in output
        assert "sk-***" in output

    def test_例外のトレースバック中のapiキーが伏せ字になる(self) -> None:
        try:
            raise RuntimeError(f"認証に失敗しました: {_KEY}")
        except RuntimeError:
            record = logging.LogRecord(
                "x", logging.ERROR, __file__, 1, "失敗", (), exc_info=sys.exc_info()
            )

        output = _format(record)

        assert "Traceback" in output
        assert _KEY not in output

    def test_apiキーを含まないメッセージは変わらない(self) -> None:
        assert _format(_record("sk-短い 普通のメッセージ")) == (
            "kawaraban_maker.test sk-短い 普通のメッセージ"
        )


class TestConfigureLogging:
    def test_ログファイルが作られ出力される(self, tmp_path: Path) -> None:
        log_dir = tmp_path / "logs"
        configure_logging(log_dir)

        logging.getLogger("kawaraban_maker.sample").info("起動しました")

        assert "起動しました" in (log_dir / "app.log").read_text(encoding="utf-8")

    def test_子ロガーのapiキーもファイルで伏せ字になる(self, tmp_path: Path) -> None:
        configure_logging(tmp_path)

        logging.getLogger("kawaraban_maker.child").warning("key=%s", _KEY)

        content = (tmp_path / "app.log").read_text(encoding="utf-8")
        assert _KEY not in content
        assert "sk-***" in content

    def test_logger_exceptionのトレースバックもファイルで伏せ字になる(self, tmp_path: Path) -> None:
        configure_logging(tmp_path)

        try:
            raise ValueError(_KEY)
        except ValueError:
            logging.getLogger("kawaraban_maker.child").exception("想定外のエラー")

        content = (tmp_path / "app.log").read_text(encoding="utf-8")
        assert "ValueError" in content
        assert _KEY not in content

    def test_二度呼んでもハンドラーが増えない(self, tmp_path: Path) -> None:
        root = logging.getLogger()
        configure_logging(tmp_path)
        count = len(root.handlers)

        configure_logging(tmp_path)

        assert len(root.handlers) == count

    @pytest.mark.parametrize("name", ["uvicorn.error", "uvicorn.access"])
    def test_uvicornが付けたハンドラーを外し伏せ字のハンドラーに集約する(
        self, tmp_path: Path, name: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        logger = logging.getLogger(name)
        logger.addHandler(logging.StreamHandler())
        logger.propagate = False

        configure_logging(tmp_path)
        logger.warning("url=/api?key=%s", _KEY)

        assert logger.handlers == []
        assert logger.propagate is True
        assert _KEY not in (tmp_path / "app.log").read_text(encoding="utf-8")
        assert _KEY not in capsys.readouterr().err

    def test_uvicornのロガーにも伏せ字のフォーマッターが設定される(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        configure_logging(tmp_path)

        logging.getLogger("uvicorn.error").error("key=%s", _KEY)

        content = (tmp_path / "app.log").read_text(encoding="utf-8")
        assert "key=sk-***" in content
        assert _KEY not in content
        assert _KEY not in capsys.readouterr().err
