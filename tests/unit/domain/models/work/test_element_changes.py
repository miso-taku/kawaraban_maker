"""構成要素の変更内容のテスト."""

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.domain.models.work.version_draft import ElementChanges
from tests.fakes.builders import an_asset


def test_変更が1つもない場合ValueErrorになる() -> None:
    with pytest.raises(ValueError, match="変更"):
        ElementChanges()


def test_値を指定した項目が変更した構成要素になる() -> None:
    changes = ElementChanges(
        title="新しい表題",
        headline="新しい見出し",
        body="新しい本文",
        publisher=Publisher("瓦版屋"),
        issue_date_text="嘉永六年六月四日",
        background=an_asset(AssetKind.BACKGROUND),
        illustration=an_asset(AssetKind.ILLUSTRATION),
    )

    assert changes.changed_elements == frozenset(ElementKind)


def test_本文だけを変更した場合は本文だけが変更した構成要素になる() -> None:
    assert ElementChanges(body="新しい本文").changed_elements == frozenset({ElementKind.BODY})


def test_変更した文章の構成要素の記述を持てる() -> None:
    claim = Claim("創作した本文", ClaimKind.FICTION, ElementKind.BODY)

    assert ElementChanges(body="新しい本文", claims=(claim,)).claims == (claim,)


def test_変更していない構成要素の記述を持つ場合ValueErrorになる() -> None:
    claim = Claim("表題", ClaimKind.FICTION, ElementKind.TITLE)

    with pytest.raises(ValueError, match="記述"):
        ElementChanges(body="新しい本文", claims=(claim,))


def test_文章以外の構成要素の記述を持つ場合ValueErrorになる() -> None:
    claim = Claim("発行元", ClaimKind.FICTION, ElementKind.PUBLISHER)

    with pytest.raises(ValueError, match="記述"):
        ElementChanges(publisher=Publisher("瓦版屋"), claims=(claim,))


@pytest.mark.parametrize(
    ("kind", "field"),
    [(AssetKind.ILLUSTRATION, "background"), (AssetKind.BACKGROUND, "illustration")],
)
def test_種類の異なる画像素材を指定した場合ValueErrorになる(kind: AssetKind, field: str) -> None:
    with pytest.raises(ValueError, match="種類"):
        ElementChanges(**{field: an_asset(kind)})  # type: ignore[arg-type]
