"""AIエージェントのポートの入出力のテスト."""

import pytest

from kawaraban_maker.application.ports.agent_result import AgentResult, AIServiceError
from kawaraban_maker.application.ports.illustrator import GeneratedImage
from kawaraban_maker.application.ports.reporter import RevisionRequest, WrittenArticle
from kawaraban_maker.domain.models.shared.medium import ElementKind, Medium
from kawaraban_maker.domain.models.shared.review_result import QualityItem
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from tests.fakes.builders import a_finding, a_usage, an_article
from tests.fakes.images import a_png


class TestWrittenArticle:
    def test_記事と記述を持つ(self) -> None:
        claims = [Claim("黒船来航", ClaimKind.FICTION, ElementKind.TITLE)]

        written = WrittenArticle(an_article(), claims)  # type: ignore[arg-type]

        assert written.claims == (Claim("黒船来航", ClaimKind.FICTION, ElementKind.TITLE),)

    def test_文章以外の構成要素の記述は持てない(self) -> None:
        with pytest.raises(ValueError, match="記述"):
            WrittenArticle(
                an_article(), (Claim("挿絵", ClaimKind.FICTION, ElementKind.ILLUSTRATION),)
            )

    def test_媒体にない構成要素の記述は持てない(self) -> None:
        with pytest.raises(ValueError, match="記述"):
            WrittenArticle(
                an_article(Medium.TATEFUDA),
                (Claim("見出し", ClaimKind.FICTION, ElementKind.HEADLINE),),
            )


class TestRevisionRequest:
    def test_文章の構成要素を対象にできる(self) -> None:
        request = RevisionRequest(
            frozenset({ElementKind.BODY}), (a_finding(QualityItem.QA16_WRITING_STYLE),)
        )

        assert request.targets == {ElementKind.BODY}
        assert not request.shorten

    def test_対象が空なら作れない(self) -> None:
        with pytest.raises(ValueError, match="対象"):
            RevisionRequest(frozenset())

    @pytest.mark.parametrize(
        "element", [ElementKind.ILLUSTRATION, ElementKind.PUBLISHER, ElementKind.ISSUE_DATE]
    )
    def test_文章以外は対象にできない(self, element: ElementKind) -> None:
        with pytest.raises(ValueError, match="文章"):
            RevisionRequest(frozenset({element}))


class TestGeneratedImage:
    def test_PNGと画像生成指示を持つ(self) -> None:
        image = GeneratedImage(a_png(), "黒船の木版画。文字を描かない")

        assert image.png.startswith(b"\x89PNG")

    def test_空の画像は作れない(self) -> None:
        with pytest.raises(ValueError, match="画像"):
            GeneratedImage(b"", "指示")

    def test_画像生成指示が空なら作れない(self) -> None:
        with pytest.raises(ValueError, match="指示"):
            GeneratedImage(a_png(), " ")


class TestAgentResult:
    def test_利用量はタプルで保持する(self) -> None:
        usages = [a_usage()]

        result = AgentResult("値", usages)  # type: ignore[arg-type]
        usages.append(a_usage())

        assert result.value == "値"
        assert result.usages == (a_usage(),)


class TestAIServiceError:
    def test_利用者向けメッセージと再試行の可否を持つ(self) -> None:
        error = AIServiceError("AIサービスに接続できませんでした", retryable=True)

        assert error.message == "AIサービスに接続できませんでした"
        assert error.retryable
        assert str(error) == "AIサービスに接続できませんでした"
