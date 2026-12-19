"""歴史解説の表示内容（commentary_views）のテスト."""

from dataclasses import replace

from kawaraban_maker.application.dto.commentary_views import DISCLAIMER, CommentaryView
from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.shared.review_result import QualityItem
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.historical_date import (
    DatePrecision,
    HistoricalDate,
    WarekiDate,
)
from kawaraban_maker.domain.models.work.historical_research import LaterDevelopment
from kawaraban_maker.domain.models.work.version import Version
from tests.fakes.builders import a_draft, a_research, a_review, a_source, a_work

_PERRY_DAY = HistoricalDate(1853, DatePrecision.DAY, 7, 8)


def _version(research=None, review="default") -> Version:  # type: ignore[no-untyped-def]
    work = a_work()
    version = work.version(1)
    if research is None and review == "default":
        return version
    draft = a_draft()
    draft = replace(
        draft,
        research=research or draft.research,
        review=a_review() if review == "default" else review,
    )
    return replace(version, draft=draft)


class Test歴史解説の内容:
    def test_調査結果をそのまま返す(self) -> None:
        version = _version()
        research = version.research

        view = CommentaryView.of(version)

        assert view.official_name == research.official_name
        assert view.location == research.location
        assert view.summary == research.summary
        assert view.background == research.background
        assert view.uncertainties == research.uncertainties
        assert view.disclaimer == DISCLAIMER

    def test_報道時点は西暦で示し和暦があれば併記する(self) -> None:
        research = replace(a_research(), wareki_hint=WarekiDate("嘉永", 6, 6, 3))

        view = CommentaryView.of(_version(research))

        assert view.reporting_point.date_text == "1853年7月8日（嘉永6年6月3日）"
        assert view.reporting_point.place == "浦賀"
        assert view.reporting_point.selection_reason == "艦隊が来航した日"

    def test_和暦がなければ西暦だけで示す(self) -> None:
        view = CommentaryView.of(_version())

        assert view.reporting_point.date_text == "1853年7月8日"

    def test_記述の分類と根拠資料を返す(self) -> None:
        source = a_source()
        claims = (
            Claim(
                "浦賀沖に来航", ClaimKind.FACT, ElementKind.BODY, (source.source_id,), "資料あり"
            ),
            Claim("町人ども大いに騒ぎ", ClaimKind.FICTION, ElementKind.BODY, (), "想像した脚色"),
            Claim("幕府も警戒", ClaimKind.INFERENCE, ElementKind.HEADLINE),
        )
        research = a_research(claims=claims, sources=(source,))

        view = CommentaryView.of(_version(research))

        assert [(c.kind, c.target, c.source_ids, c.note) for c in view.claims] == [
            ("fact", "body", (source.source_id,), "資料あり"),
            ("fiction", "body", (), "想像した脚色"),
            ("inference", "headline", (), ""),
        ]
        assert view.claims[0].text == "浦賀沖に来航"

    def test_参考資料の抜粋と取得日時を返す(self) -> None:
        source = a_source()

        view = CommentaryView.of(_version(a_research(sources=(source,))))

        (shown,) = view.sources
        assert shown.source_id == source.source_id
        assert shown.title == source.title
        assert shown.origin == source.origin
        assert shown.url == source.url
        assert shown.retrieved_at == source.retrieved_at
        assert shown.excerpt == source.excerpt

    def test_後世の情報は日付の表記を付けて返す(self) -> None:
        source = a_source()
        later = (
            LaterDevelopment(
                "翌年、日米和親条約が結ばれた", HistoricalDate(1854, DatePrecision.YEAR)
            ),
            LaterDevelopment("のちに開国が進んだ", None, (source.source_id,)),
        )
        research = replace(a_research(sources=(source,)), later_developments=later)

        view = CommentaryView.of(_version(research))

        assert [(d.description, d.date_text, d.source_ids) for d in view.later_developments] == [
            ("翌年、日米和親条約が結ばれた", "1854年", ()),
            ("のちに開国が進んだ", None, (source.source_id,)),
        ]

    def test_考証結果の合否と点数を項目の識別子で返す(self) -> None:
        review = a_review(
            failed=(QualityItem.QA14_SOURCE_VALIDITY,),
            scores={QualityItem.QA16_WRITING_STYLE: 78},
        )

        view = CommentaryView.of(_version(review=review))

        assert view.review.performed is True
        assert view.review.mandatory_passed == {
            "QA-11": True,
            "QA-12": True,
            "QA-13": True,
            "QA-14": False,
        }
        assert view.review.scores == {"QA-16": 78}

    def test_考証をしていないバージョンは考証なしで返す(self) -> None:
        view = CommentaryView.of(_version(review=None))

        assert view.review.performed is False
        assert view.review.mandatory_passed == {}
        assert view.review.scores == {}

    def test_記述がなくても返せる(self) -> None:
        view = CommentaryView.of(_version(a_research(claims=())))

        assert view.claims == ()
