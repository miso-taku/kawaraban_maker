"""参考資料のテスト."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from kawaraban_maker.domain.models.work.source import Source

RETRIEVED_AT = datetime(2026, 12, 19, tzinfo=UTC)


def _source(url: str | None = "https://example.com/kurofune", title: str = "黒船来航") -> Source:
    return Source(uuid4(), title, "国立公文書館", url, RETRIEVED_AT, "嘉永六年六月三日")


@pytest.mark.parametrize("url", ["https://example.com", "http://example.com", None])
def test_httpかhttpsのURLかURLなしを受け付ける(url: str | None) -> None:
    assert _source(url=url).url == url


@pytest.mark.parametrize("url", ["javascript:alert(1)", "ftp://example.com", "file:///etc/passwd"])
def test_http以外のURLの場合ValueErrorになる(url: str) -> None:
    with pytest.raises(ValueError, match="http"):
        _source(url=url)


def test_資料名が空の場合ValueErrorになる() -> None:
    with pytest.raises(ValueError, match="資料名"):
        _source(title=" ")


def test_取得元が空の場合ValueErrorになる() -> None:
    with pytest.raises(ValueError, match="取得元"):
        Source(uuid4(), "資料", " ", None, RETRIEVED_AT, "")


@pytest.mark.parametrize("url", ["http://", "https://", "https:///path"])
def test_ホストのないURLの場合ValueErrorになる(url: str) -> None:
    with pytest.raises(ValueError, match="http"):
        _source(url=url)


def test_根拠となる抜粋が空の場合ValueErrorになる() -> None:
    with pytest.raises(ValueError, match="抜粋"):
        Source(uuid4(), "資料", "取得元", None, RETRIEVED_AT, " ")
