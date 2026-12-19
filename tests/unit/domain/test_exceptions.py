"""ドメイン例外のテスト."""

import pytest

from kawaraban_maker.domain.exceptions import (
    AssetNotFoundError,
    DomainError,
    ElementNotInMediumError,
    EventNotIdentifiedError,
    GenerationAlreadyRunningError,
    InsufficientSourcesError,
    InvalidJobTransitionError,
    VersionNotFoundError,
)


@pytest.mark.parametrize(
    "error_type",
    [
        VersionNotFoundError,
        ElementNotInMediumError,
        InvalidJobTransitionError,
        GenerationAlreadyRunningError,
        AssetNotFoundError,
        EventNotIdentifiedError,
        InsufficientSourcesError,
    ],
)
def test_個別のドメイン例外はDomainErrorとして捕捉できる(error_type: type[Exception]) -> None:
    with pytest.raises(DomainError, match="理由"):
        raise error_type("理由")


def test_DomainErrorはValueErrorではない() -> None:
    assert not issubclass(DomainError, ValueError)
