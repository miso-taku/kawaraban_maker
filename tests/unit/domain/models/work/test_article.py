"""記事のテスト."""

import pytest

from kawaraban_maker.domain.exceptions import ElementNotInMediumError
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.article import Article


def _kawaraban(**overrides: str | None) -> Article:
    values: dict[str, str | None] = {
        "title": "黒船来航",
        "headline": "浦賀沖に異国船",
        "body": "本文",
    }
    values.update(overrides)
    return Article(
        Medium.KAWARABAN, values["title"] or "", values["body"] or "", values["headline"]
    )


class TestArticleValidation:
    def test_瓦版は表題と見出しと本文を持つ(self) -> None:
        article = _kawaraban()

        assert (article.title, article.headline, article.body) == (
            "黒船来航",
            "浦賀沖に異国船",
            "本文",
        )

    def test_立て札は見出しなしで作れる(self) -> None:
        article = Article(Medium.TATEFUDA, "高札", "告知内容", None)

        assert article.headline is None

    @pytest.mark.parametrize("field", ["title", "body"])
    def test_表題か本文が空白のみの場合ValueErrorになる(self, field: str) -> None:
        with pytest.raises(ValueError, match="表題と本文は必須"):
            _kawaraban(**{field: "  "})

    @pytest.mark.parametrize("headline", [None, "", "  "])
    def test_瓦版に見出しがない場合ValueErrorになる(self, headline: str | None) -> None:
        with pytest.raises(ValueError, match="瓦版には見出しが必要"):
            Article(Medium.KAWARABAN, "表題", "本文", headline)

    def test_立て札に見出しを渡した場合ValueErrorになる(self) -> None:
        with pytest.raises(ValueError, match="立て札は見出しを持ちません"):
            Article(Medium.TATEFUDA, "高札", "告知内容", "見出し")

    def test_目安を外れるだけの長さは受け付ける(self) -> None:
        article = _kawaraban(title="あ" * 13, body="あ" * 301)

        assert len(article.body) == 301

    @pytest.mark.parametrize(("field", "limit"), [("title", 24), ("headline", 40), ("body", 600)])
    def test_目安の上限の2倍まで受け付ける(self, field: str, limit: int) -> None:
        assert len(getattr(_kawaraban(**{field: "あ" * limit}), field)) == limit

    @pytest.mark.parametrize(("field", "limit"), [("title", 24), ("headline", 40), ("body", 600)])
    def test_目安の上限の2倍を超える場合ValueErrorになる(self, field: str, limit: int) -> None:
        with pytest.raises(ValueError, match="長すぎます"):
            _kawaraban(**{field: "あ" * (limit + 1)})

    def test_立て札の本文の上限は立て札の目安で判定する(self) -> None:
        with pytest.raises(ValueError, match="長すぎます"):
            Article(Medium.TATEFUDA, "高札", "あ" * 301, None)


class TestReplaceElement:
    @pytest.mark.parametrize(
        ("element", "field"),
        [
            (ElementKind.TITLE, "title"),
            (ElementKind.HEADLINE, "headline"),
            (ElementKind.BODY, "body"),
        ],
    )
    def test_指定した構成要素だけを差し替える(self, element: ElementKind, field: str) -> None:
        original = _kawaraban()

        replaced = original.replace_element(element, "新しい文章")

        assert getattr(replaced, field) == "新しい文章"
        for other in {"title", "headline", "body"} - {field}:
            assert getattr(replaced, other) == getattr(original, other)
        assert original == _kawaraban()

    def test_立て札の見出しは差し替えられない(self) -> None:
        article = Article(Medium.TATEFUDA, "高札", "告知内容", None)

        with pytest.raises(ElementNotInMediumError):
            article.replace_element(ElementKind.HEADLINE, "見出し")

    @pytest.mark.parametrize("element", [ElementKind.PUBLISHER, ElementKind.BACKGROUND])
    def test_文章以外の構成要素はValueErrorになる(self, element: ElementKind) -> None:
        with pytest.raises(ValueError, match="記事の構成要素ではありません"):
            _kawaraban().replace_element(element, "文章")

    def test_差し替え後の記事も検証される(self) -> None:
        with pytest.raises(ValueError, match="表題と本文は必須"):
            _kawaraban().replace_element(ElementKind.BODY, " ")
