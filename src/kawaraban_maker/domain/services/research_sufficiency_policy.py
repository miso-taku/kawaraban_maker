"""調査結果の受け入れルール."""

from typing import ClassVar

from kawaraban_maker.domain.exceptions import EventNotIdentifiedError, InsufficientSourcesError


class ResearchSufficiencyPolicy:
    """出来事を特定でき、裏付ける資料が足りているかを判定する（FR-010, TBD-05）."""

    MIN_SOURCES: ClassVar[int] = 1

    @classmethod
    def ensure(cls, identified: bool, verified_source_count: int) -> None:
        """調査結果として受け入れられなければ例外にする.

        Args:
            identified: 資料から出来事を特定できたか。
            verified_source_count: Web検索で実際に確認できた参考資料の数。

        Raises:
            EventNotIdentifiedError: 出来事を特定できない。
            InsufficientSourcesError: 特定できたが、確認できた資料が足りない。
        """
        if not identified:
            raise EventNotIdentifiedError("出来事を資料で特定できませんでした")
        if verified_source_count < cls.MIN_SOURCES:
            raise InsufficientSourcesError("出来事を裏付ける資料が確認できませんでした")
