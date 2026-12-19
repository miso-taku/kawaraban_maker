"""未設定のAIエージェント（フェイクAIでない起動で使う仮の実装）のテスト."""

from collections.abc import Awaitable, Callable
from typing import Any

import pytest

from kawaraban_maker.application.ports.agent_result import AIServiceError
from kawaraban_maker.application.ports.reporter import RevisionRequest
from kawaraban_maker.domain.models.shared.event_query import EventQuery
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.infrastructure.ai.unconfigured import (
    UnconfiguredEditorInChief,
    UnconfiguredHistoricalReviewer,
    UnconfiguredHistoryResearcher,
    UnconfiguredIllustrator,
    UnconfiguredReporter,
)
from tests.fakes.builders import a_research, a_written_article, an_editorial_plan

CALLS: list[Callable[[], Awaitable[Any]]] = [
    lambda: UnconfiguredHistoryResearcher().research(EventQuery("黒船来航"), Medium.KAWARABAN),
    lambda: UnconfiguredEditorInChief().plan(a_research(), Medium.KAWARABAN, Publisher.default()),
    lambda: UnconfiguredReporter().write(a_research(), an_editorial_plan()),
    lambda: UnconfiguredReporter().revise(
        a_research(),
        an_editorial_plan(),
        a_written_article(),
        RevisionRequest(frozenset({ElementKind.BODY})),
    ),
    lambda: UnconfiguredIllustrator().illustrate(
        an_editorial_plan(), Medium.KAWARABAN, AssetKind.ILLUSTRATION
    ),
    lambda: UnconfiguredHistoricalReviewer().review(a_research(), a_written_article(), None),
]


@pytest.mark.parametrize("call", CALLS)
async def test_呼ばれると再試行できないAIサービスの異常にする(
    call: Callable[[], Awaitable[Any]],
) -> None:
    with pytest.raises(AIServiceError) as caught:
        await call()

    assert not caught.value.retryable
    assert "設定" in caught.value.message
