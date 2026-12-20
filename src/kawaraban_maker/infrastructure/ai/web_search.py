"""Web検索. 検索で実際に取得した資料（検索結果）だけを参考資料の候補にする（FR-107）."""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from html import escape
from urllib.parse import urlsplit

from pydantic_ai import Agent
from pydantic_ai.capabilities import NativeTool
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIResponsesModelSettings
from pydantic_ai.native_tools import WebSearchTool
from pydantic_ai.usage import RunUsage

from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import Medium
from kawaraban_maker.infrastructure.ai.prompts.loader import load_prompt

MAX_EXCERPT_LENGTH = 400
MAX_ATTEMPTS = 4  # 引用が得られなかったときの検索の最大回数
_EXCERPT_SEPARATOR = "／"
_ALLOWED_SCHEMES = frozenset({"http", "https"})
_PAREN_LINK = re.compile(r"[(（]\s*\[[^\]]*\]\([^)]*\)\s*[)）]")
_MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


@dataclass(frozen=True)
class SearchHit:
    """検索結果. Web検索で実際に取得した資料のURL・タイトル・根拠の抜粋."""

    url: str
    title: str
    excerpt: str

    def __post_init__(self) -> None:
        parts = urlsplit(self.url)
        if (
            parts.scheme not in _ALLOWED_SCHEMES
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
        ):
            raise ValueError("URLはホストを含み認証情報のないhttp(s)のみ扱います")
        if not self.title.strip() or not self.excerpt.strip():
            raise ValueError("タイトルと抜粋は必須です")


@dataclass(frozen=True)
class SearchFindings:
    """検索担当の成果. 調査メモと検索結果、その利用量."""

    memo: str
    hits: tuple[SearchHit, ...]
    usage: RunUsage


class WebSearcher(ABC):
    """出来事をWeb検索で調べる."""

    @abstractmethod
    async def search(self, event_query: EventQuery, medium: Medium) -> SearchFindings:
        """出来事を検索し、調査メモと検索結果を返す."""


_TRACKING_PARAM = re.compile(r"([?&])utm_source=openai(&|$)")


def _clean_url(url: str) -> str:
    """OpenAI が付ける追跡用のクエリ（utm_source=openai）だけを除く. ほかの部分は変えない."""

    def drop(match: re.Match[str]) -> str:
        return match.group(1) if match.group(2) else ""

    return _TRACKING_PARAM.sub(drop, url, count=1)


def _excerpt_at(text: str, start: int, fallback: str) -> str:
    """引用された位置を含む行から、Markdownのリンク記法を除いた抜粋を作る."""
    if not 0 <= start < len(text):
        return fallback
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    line = text[line_start : len(text) if line_end < 0 else line_end]
    plain = _MARKDOWN_LINK.sub(r"\1", _PAREN_LINK.sub("", line)).strip()
    return plain or fallback


def _merge_excerpts(excerpts: list[str]) -> str:
    merged = _EXCERPT_SEPARATOR.join(dict.fromkeys(excerpts))
    if len(merged) <= MAX_EXCERPT_LENGTH:
        return merged
    return merged[: MAX_EXCERPT_LENGTH - 1] + "…"


def _citations(text: str, details: dict[str, object] | None) -> list[tuple[str, str, str]]:
    """TextPart の url_citation 注釈から (URL, タイトル, 抜粋) を取り出す."""
    annotations = (details or {}).get("annotations")
    found: list[tuple[str, str, str]] = []
    if not isinstance(annotations, list):
        return found
    for annotation in annotations:
        if not isinstance(annotation, dict) or annotation.get("type") != "url_citation":
            continue
        url, title, start = (
            annotation.get("url"),
            annotation.get("title"),
            annotation.get("start_index"),
        )
        if not isinstance(url, str):
            continue
        host = urlsplit(url).netloc
        shown = title.strip() if isinstance(title, str) and title.strip() else host
        index = start if isinstance(start, int) else -1
        found.append((_clean_url(url), shown, _excerpt_at(text, index, shown)))
    return found


def _collect_hits(responses: list[ModelResponse]) -> tuple[str, tuple[SearchHit, ...]]:
    memo_parts: list[str] = []
    order: list[str] = []
    titles: dict[str, str] = {}
    excerpts: dict[str, list[str]] = {}
    for response in responses:
        for part in response.parts:
            if not isinstance(part, TextPart):
                continue
            memo_parts.append(part.content)
            for url, title, excerpt in _citations(part.content, part.provider_details):
                if urlsplit(url).scheme not in _ALLOWED_SCHEMES:
                    continue
                if url not in titles:
                    order.append(url)
                    titles[url] = title
                excerpts.setdefault(url, []).append(excerpt)
    hits: list[SearchHit] = []
    for url in order:
        try:
            hits.append(SearchHit(url, titles[url], _merge_excerpts(excerpts[url])))
        except ValueError:
            continue
    return "\n".join(memo_parts), tuple(hits)


class PydanticAIWebSearcher(WebSearcher):
    """PydanticAI のエージェントに OpenAI の Web検索ツールを使わせる."""

    def __init__(self, model: Model, timeout_seconds: float, prompt_version: str = "v1") -> None:
        settings = OpenAIResponsesModelSettings(
            openai_include_raw_annotations=True,
            openai_include_web_search_sources=True,
            timeout=timeout_seconds,
        )
        self._agent = Agent(
            model,
            instructions=load_prompt("history_researcher", prompt_version, "search"),
            capabilities=[NativeTool(WebSearchTool(search_context_size="medium"))],
            model_settings=settings,
        )

    async def search(self, event_query: EventQuery, medium: Medium) -> SearchFindings:
        prompt = (
            f"<event>{escape(event_query.text, quote=False)}</event>\n"
            f"<medium>{medium.value}</medium>\n"
            "上の出来事についてWeb検索ツールで必ず検索し、調査メモを書いてください。"
            "<medium>は後で作る作品の種類で、検索する内容ではありません。"
        )
        usage = RunUsage()
        memo = ""
        hits: tuple[SearchHit, ...] = ()
        for _ in range(MAX_ATTEMPTS):
            result = await self._agent.run(prompt)
            usage += result.usage
            responses = [m for m in result.all_messages() if isinstance(m, ModelResponse)]
            memo, hits = _collect_hits(responses)
            if hits:  # 引用を付けずに答えることがあるため、得られるまで検索し直す
                break
        return SearchFindings(memo, hits, usage)
