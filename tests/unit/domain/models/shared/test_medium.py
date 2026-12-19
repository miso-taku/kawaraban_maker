"""媒体・構成要素・文字数の目安・媒体仕様のテスト."""

import pytest

from kawaraban_maker.domain.models.shared.medium import (
    ElementKind,
    LengthRange,
    Medium,
    MediumSpec,
)

TEXT_ELEMENTS = {ElementKind.TITLE, ElementKind.HEADLINE, ElementKind.BODY}


class TestLengthRange:
    def test_範囲内の長さを含むと判定する(self) -> None:
        length_range = LengthRange(1, 12)

        assert length_range.contains(1)
        assert length_range.contains(12)
        assert not length_range.contains(0)
        assert not length_range.contains(13)

    @pytest.mark.parametrize(("minimum", "maximum"), [(-1, 3), (5, 4)])
    def test_範囲が不正な場合ValueErrorになる(self, minimum: int, maximum: int) -> None:
        with pytest.raises(ValueError, match="文字数の範囲"):
            LengthRange(minimum, maximum)

    def test_最小と最大が等しい範囲を作れる(self) -> None:
        assert LengthRange(0, 0).contains(0)


class TestMediumSpec:
    def test_瓦版はすべての構成要素を持つ(self) -> None:
        spec = MediumSpec.of(Medium.KAWARABAN)

        assert spec.elements == frozenset(ElementKind)
        assert spec.has(ElementKind.HEADLINE)
        assert spec.has(ElementKind.ILLUSTRATION)
        assert spec.title_length == LengthRange(1, 12)
        assert spec.headline_length == LengthRange(1, 20)
        assert spec.body_length == LengthRange(150, 300)

    def test_立て札は見出しと挿絵を持たない(self) -> None:
        spec = MediumSpec.of(Medium.TATEFUDA)

        assert not spec.has(ElementKind.HEADLINE)
        assert not spec.has(ElementKind.ILLUSTRATION)
        assert spec.has(ElementKind.BODY)
        assert spec.headline_length is None
        assert spec.title_length == LengthRange(1, 10)
        assert spec.body_length == LengthRange(80, 150)

    @pytest.mark.parametrize("medium", list(Medium))
    def test_仕様は媒体を保持する(self, medium: Medium) -> None:
        assert MediumSpec.of(medium).medium is medium

    def test_文章の構成要素を判定できる(self) -> None:
        assert {e for e in ElementKind if e.is_text} == TEXT_ELEMENTS


@pytest.mark.parametrize(
    ("medium", "expected"), [(Medium.KAWARABAN, True), (Medium.TATEFUDA, False)]
)
def test_挿絵の有無は媒体仕様に挿絵があるかで決まる(medium: Medium, expected: bool) -> None:
    assert MediumSpec.of(medium).has_illustration is expected
