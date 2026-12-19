"""記者の出力 → WrittenArticle の変換のテスト."""

from typing import Any

import pytest

from kawaraban_maker.application.ports.reporter import RevisionRequest
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.mappers.reporter_mapper import (
    map_revised_article,
    map_written_article,
)
from kawaraban_maker.infrastructure.ai.schemas.reporter_output import ReporterOutput
from tests.fakes.builders import a_research, a_written_article

RESEARCH = a_research()
SOURCE_ID = RESEARCH.sources[0].source_id
BODY = "浦賀の沖に見慣れぬ黒き船あらわれ、役人衆は急ぎ江戸へ早馬を走らせたり。" * 5


def _output(**overrides: Any) -> ReporterOutput:
    values: dict[str, Any] = {
        "title": "黒船来航",
        "headline": "浦賀沖に異国船",
        "body": BODY,
        "claims": [
            {
                "text": "浦賀沖に黒船が来航した",
                "kind": "fact",
                "target": "body",
                "source_ids": ["s1"],
            },
            {"text": "見物人が集まった", "kind": "inference", "target": "body"},
            {"text": "黒船来航", "kind": "fiction", "target": "title", "note": "瓦版風の表題"},
        ],
    }
    values.update(overrides)
    return ReporterOutput.model_validate(values)


class TestWrite:
    def test_記事と分類した記述を作る(self) -> None:
        written = map_written_article(_output(), RESEARCH, Medium.KAWARABAN)

        assert written.article.title == "黒船来航"
        assert written.article.headline == "浦賀沖に異国船"
        assert written.article.body == BODY
        kinds = [(c.kind, c.target) for c in written.claims]
        assert kinds == [
            (ClaimKind.FACT, ElementKind.BODY),
            (ClaimKind.INFERENCE, ElementKind.BODY),
            (ClaimKind.FICTION, ElementKind.TITLE),
        ]
        assert written.claims[0].source_ids == (SOURCE_ID,)
        assert written.claims[2].note == "瓦版風の表題"

    def test_本文の改行や字下げはそのまま保持する(self) -> None:
        body = "　一、浦賀沖に黒船。\n　二、役人が急行。" + "あ" * 150

        written = map_written_article(_output(body=body), RESEARCH, Medium.KAWARABAN)

        assert written.article.body == body

    def test_実在しない資料番号は捨て根拠がなくなった史実は推察に落とす(self) -> None:
        claims = [
            {"text": "浦賀沖に来航", "kind": "fact", "target": "body", "source_ids": ["s9", "url"]}
        ]

        written = map_written_article(_output(claims=claims), RESEARCH, Medium.KAWARABAN)

        assert written.claims[0].kind is ClaimKind.INFERENCE
        assert written.claims[0].source_ids == ()

    def test_立て札では見出しを捨て見出しの記述も捨てる(self) -> None:
        claims = [
            {"text": "見出し", "kind": "fiction", "target": "headline"},
            {"text": "告知", "kind": "fiction", "target": "body"},
        ]
        body = "あ" * 100

        written = map_written_article(
            _output(headline="立て札に見出しはない", body=body, claims=claims),
            RESEARCH,
            Medium.TATEFUDA,
        )

        assert written.article.headline is None
        assert [c.target for c in written.claims] == [ElementKind.BODY]

    def test_本文が空の記述は捨てる(self) -> None:
        claims = [{"text": "  ", "kind": "fiction", "target": "body"}]

        assert map_written_article(_output(claims=claims), RESEARCH, Medium.KAWARABAN).claims == ()

    @pytest.mark.parametrize(
        "overrides",
        [
            {"title": " "},
            {"body": ""},
            {"headline": None},
            {"title": "あ" * 100},
        ],
    )
    def test_記事として成り立たない出力は形式不正になる(self, overrides: dict[str, Any]) -> None:
        with pytest.raises(MalformedOutputError):
            map_written_article(_output(**overrides), RESEARCH, Medium.KAWARABAN)


def _current() -> Any:
    base = a_written_article()
    return type(base)(
        base.article,
        (
            Claim("浦賀沖に来航", ClaimKind.FACT, ElementKind.BODY, (SOURCE_ID,)),
            Claim("黒船来航", ClaimKind.FICTION, ElementKind.TITLE),
            Claim("浦賀沖に異国船", ClaimKind.FICTION, ElementKind.HEADLINE),
        ),
    )


class TestRevise:
    def test_対象の文章だけを置き換え対象外は維持する(self) -> None:
        current = _current()
        request = RevisionRequest(frozenset({ElementKind.BODY}))
        output = _output(title="別の表題", headline="別の見出し", body=BODY)

        revised = map_revised_article(output, RESEARCH, current, request)

        assert revised.article.body == BODY
        assert revised.article.title == current.article.title
        assert revised.article.headline == current.article.headline

    def test_対象の要素の記述だけを入れ替え対象外の記述は維持する(self) -> None:
        current = _current()
        request = RevisionRequest(frozenset({ElementKind.BODY}))
        claims = [
            {"text": "新しい史実", "kind": "fact", "target": "body", "source_ids": ["s1"]},
            {"text": "出力の表題の記述", "kind": "fiction", "target": "title"},
        ]

        revised = map_revised_article(_output(claims=claims), RESEARCH, current, request)

        assert [c.text for c in revised.claims] == ["黒船来航", "浦賀沖に異国船", "新しい史実"]

    def test_複数の対象を置き換える(self) -> None:
        request = RevisionRequest(frozenset({ElementKind.TITLE, ElementKind.HEADLINE}))

        claims = [
            {"text": "新表題", "kind": "fiction", "target": "title"},
            {"text": "新見出し", "kind": "fiction", "target": "headline"},
        ]
        revised = map_revised_article(
            _output(title="新表題", headline="新見出し", claims=claims),
            RESEARCH,
            _current(),
            request,
        )

        assert (revised.article.title, revised.article.headline) == ("新表題", "新見出し")
        assert revised.article.body == _current().article.body

    def test_立て札の見出しは対象にあっても無視する(self) -> None:
        current = a_written_article(Medium.TATEFUDA)
        request = RevisionRequest(frozenset({ElementKind.HEADLINE, ElementKind.TITLE}))

        claims = [{"text": "新しい高札", "kind": "fiction", "target": "title"}]
        revised = map_revised_article(
            _output(title="新しい高札", headline="無い見出し", claims=claims),
            RESEARCH,
            current,
            request,
        )

        assert revised.article.title == "新しい高札"
        assert revised.article.headline is None

    def test_対象の文章が出力にない場合は形式不正になる(self) -> None:
        request = RevisionRequest(frozenset({ElementKind.HEADLINE}))

        with pytest.raises(MalformedOutputError):
            map_revised_article(_output(headline=None), RESEARCH, _current(), request)

    def test_対象の文章が空の場合は形式不正になる(self) -> None:
        request = RevisionRequest(frozenset({ElementKind.BODY}))

        with pytest.raises(MalformedOutputError):
            map_revised_article(_output(body=" "), RESEARCH, _current(), request)

    def test_書き直した要素の記述が1件もなければ形式不正になる(self) -> None:
        request = RevisionRequest(frozenset({ElementKind.BODY}))
        claims = [{"text": "表題の記述だけ", "kind": "fiction", "target": "title"}]

        with pytest.raises(MalformedOutputError, match="記述"):
            map_revised_article(_output(claims=claims), RESEARCH, _current(), request)

    def test_媒体にある対象が1つもなければ形式不正になる(self) -> None:
        current = a_written_article(Medium.TATEFUDA)
        request = RevisionRequest(frozenset({ElementKind.HEADLINE}))

        with pytest.raises(MalformedOutputError, match="対象"):
            map_revised_article(_output(), RESEARCH, current, request)
