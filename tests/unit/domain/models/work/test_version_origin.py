"""バージョンの由来のテスト."""

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.work.version_origin import VersionOrigin, VersionOriginKind


def test_変更した構成要素と追加指示を持つ由来を作れる() -> None:
    origin = VersionOrigin(
        VersionOriginKind.REGENERATION, frozenset({ElementKind.BODY}), "もっと簡潔に"
    )

    assert origin.changed_elements == frozenset({ElementKind.BODY})
    assert origin.instruction == "もっと簡潔に"


def test_変更した構成要素が空の場合ValueErrorになる() -> None:
    with pytest.raises(ValueError, match="変更した構成要素"):
        VersionOrigin(VersionOriginKind.MANUAL_EDIT, frozenset())


@pytest.mark.parametrize("instruction", ["", "   "])
def test_空白だけの追加指示は指示なしとして扱う(instruction: str) -> None:
    origin = VersionOrigin(
        VersionOriginKind.MANUAL_EDIT, frozenset({ElementKind.BODY}), instruction
    )

    assert origin.instruction is None


def test_追加指示の前後の空白を除く() -> None:
    origin = VersionOrigin(
        VersionOriginKind.REGENERATION, frozenset({ElementKind.BODY}), "  簡潔に \n"
    )

    assert origin.instruction == "簡潔に"


def test_変更した構成要素はfrozensetとして保持する() -> None:
    origin = VersionOrigin(VersionOriginKind.MANUAL_EDIT, {ElementKind.BODY})  # type: ignore[arg-type]

    assert isinstance(origin.changed_elements, frozenset)
