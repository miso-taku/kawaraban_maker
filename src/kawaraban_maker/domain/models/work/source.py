"""参考資料."""

from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit
from uuid import UUID

_ALLOWED_URL_SCHEMES = frozenset({"http", "https"})


def _is_web_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme in _ALLOWED_URL_SCHEMES and bool(parts.netloc)


@dataclass(frozen=True)
class Source:
    """参考資料. Web検索で実際に取得したものだけを登録する（FR-107）."""

    source_id: UUID
    title: str  # 資料名
    origin: str  # 取得元（サイト名・発行元）
    url: str | None  # 参照URL（取得できた場合）
    retrieved_at: datetime  # 取得日時
    excerpt: str  # 根拠となる抜粋（FR-508）

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("資料名は必須です")
        if not self.origin.strip():
            raise ValueError("取得元は必須です")
        if not self.excerpt.strip():
            raise ValueError("根拠となる抜粋は必須です")  # FR-508
        if self.url is not None and not _is_web_url(self.url):
            raise ValueError("URLはホストを含むhttp(s)のみ扱います")
