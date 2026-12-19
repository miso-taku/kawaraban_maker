"""テスト用の組版（ブラウザを使わず、決まった画像と検査結果を返す）."""

from collections.abc import Sequence

from kawaraban_maker.application.ports.typesetter import (
    TypesetRequest,
    TypesetResult,
    Typesetter,
)
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.layout_report import LayoutReport
from kawaraban_maker.domain.services.font_scale_policy import (
    FontScaleAction,
    FontScaleDecision,
    FontScalePolicy,
)
from tests.fakes.images import a_png


class FakeTypesetter(Typesetter):
    """呼ばれるたびに overflows の要素を順に「下限でも収まらない」とする（尽きたら収まる）."""

    def __init__(
        self,
        width: int = 30,
        height: int = 40,
        overflows: Sequence[frozenset[ElementKind]] = (),
    ) -> None:
        self._width = width
        self._height = height
        self._overflows = list(overflows)
        self.requests: list[TypesetRequest] = []

    async def typeset(self, request: TypesetRequest) -> TypesetResult:
        self.requests.append(request)
        overflowing = self._overflows.pop(0) if self._overflows else frozenset()
        scales = FontScalePolicy().initial_scales(request.medium)
        scales.update({element: FontScalePolicy.MIN_SCALE for element in overflowing})
        report = LayoutReport(overflowing, frozenset(), scales, self._width, self._height)
        decision = (
            FontScaleDecision(FontScaleAction.SHORTEN, scales, overflowing)
            if overflowing
            else FontScaleDecision(FontScaleAction.ACCEPT, scales)
        )
        return TypesetResult(a_png(self._width, self._height), a_png(8, 10), report, decision)

    def default_background(self, medium: Medium) -> bytes:
        return a_png(self._width, self._height)
