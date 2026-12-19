"""記述のテスト."""

from uuid import uuid4

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind


def test_史実は根拠資料とともに作れる() -> None:
    source_id = uuid4()

    claim = Claim("浦賀沖に来航", ClaimKind.FACT, ElementKind.BODY, (source_id,))

    assert claim.source_ids == (source_id,)


def test_根拠資料のない史実の記述はValueErrorになる() -> None:
    with pytest.raises(ValueError, match="根拠資料が必要"):
        Claim("浦賀沖に来航", ClaimKind.FACT, ElementKind.BODY)


@pytest.mark.parametrize("kind", [ClaimKind.INFERENCE, ClaimKind.FICTION])
def test_推察と創作は根拠資料なしで作れる(kind: ClaimKind) -> None:
    assert Claim("町人は驚いた", kind, ElementKind.BODY).source_ids == ()


def test_記述が空の場合ValueErrorになる() -> None:
    with pytest.raises(ValueError, match="記述の本文"):
        Claim(" ", ClaimKind.FICTION, ElementKind.BODY)


class TestClassified:
    def test_根拠のある史実は史実のまま作る(self) -> None:
        source_id = uuid4()

        claim = Claim.classified("浦賀沖に来航", ClaimKind.FACT, ElementKind.BODY, (source_id,))

        assert claim.kind is ClaimKind.FACT
        assert claim.source_ids == (source_id,)

    def test_根拠のない史実は推察に落とし理由を注記する(self) -> None:
        claim = Claim.classified("浦賀沖に来航", ClaimKind.FACT, ElementKind.BODY, (), "元の注記")

        assert claim.kind is ClaimKind.INFERENCE
        assert "根拠資料を確認できない" in claim.note
        assert "元の注記" in claim.note

    def test_注記がなくても降格の理由を注記する(self) -> None:
        claim = Claim.classified("浦賀沖に来航", ClaimKind.FACT, ElementKind.BODY)

        assert claim.kind is ClaimKind.INFERENCE
        assert claim.note.strip() != ""

    @pytest.mark.parametrize("kind", [ClaimKind.INFERENCE, ClaimKind.FICTION])
    def test_推察と創作はそのまま作る(self, kind: ClaimKind) -> None:
        claim = Claim.classified("町人は驚いた", kind, ElementKind.BODY, (), "注記")

        assert (claim.kind, claim.note) == (kind, "注記")
