"""記者エージェントのポート."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from kawaraban_maker.application.ports.agent_result import AgentResult
from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.shared.medium import ElementKind, MediumSpec
from kawaraban_maker.domain.models.shared.review_result import Finding
from kawaraban_maker.domain.models.work.article import Article
from kawaraban_maker.domain.models.work.claim import Claim
from kawaraban_maker.domain.models.work.historical_research import HistoricalResearch


@dataclass(frozen=True)
class WrittenArticle:
    """記者が書いた記事と、その記述の分類."""

    article: Article
    claims: tuple[Claim, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "claims", tuple(self.claims))
        spec = MediumSpec.of(self.article.medium)
        if any(not (claim.target.is_text and spec.has(claim.target)) for claim in self.claims):
            raise ValueError("記述の対象は記事の媒体にある文章の構成要素に限ります")


@dataclass(frozen=True)
class RevisionRequest:
    """記事の書き直しの依頼. 対象の文章だけを、指摘に沿って（または短く）書き直させる."""

    targets: frozenset[ElementKind]
    findings: tuple[Finding, ...] = ()
    shorten: bool = False  # 組版で枠に収まらず、短くする必要がある
    instruction: str | None = None  # 利用者の追加指示（部分再生成）

    def __post_init__(self) -> None:
        object.__setattr__(self, "targets", frozenset(self.targets))
        object.__setattr__(self, "findings", tuple(self.findings))
        if not self.targets:
            raise ValueError("書き直しの対象を1つ以上指定してください")
        if any(not element.is_text for element in self.targets):
            raise ValueError("書き直しの対象は文章の構成要素（表題・見出し・本文）に限ります")


class Reporter(ABC):
    """編集方針に沿って、媒体の文体で記事を書き、記述を史実・推察・創作に分類する（F-03）."""

    @abstractmethod
    async def write(
        self, research: HistoricalResearch, plan: EditorialPlan
    ) -> AgentResult[WrittenArticle]:
        """記事を書く.

        Raises:
            AIServiceError: AIサービスの異常.
        """

    @abstractmethod
    async def revise(
        self,
        research: HistoricalResearch,
        plan: EditorialPlan,
        current: WrittenArticle,
        request: RevisionRequest,
    ) -> AgentResult[WrittenArticle]:
        """対象の文章だけを書き直した記事を返す. 対象外の文章と記述は変えない.

        Raises:
            AIServiceError: AIサービスの異常.
        """
