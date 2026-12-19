"""調査結果の受け入れルール（ResearchSufficiencyPolicy）のテスト."""

import pytest

from kawaraban_maker.domain.exceptions import EventNotIdentifiedError, InsufficientSourcesError
from kawaraban_maker.domain.services.research_sufficiency_policy import ResearchSufficiencyPolicy


def test_特定でき資料が十分なら受け入れる() -> None:
    ResearchSufficiencyPolicy.ensure(identified=True, verified_source_count=1)


def test_資料が複数あっても受け入れる() -> None:
    ResearchSufficiencyPolicy.ensure(identified=True, verified_source_count=5)


def test_出来事を特定できなければ特定不能になる() -> None:
    with pytest.raises(EventNotIdentifiedError):
        ResearchSufficiencyPolicy.ensure(identified=False, verified_source_count=3)


def test_特定できず資料もない場合は特定不能を優先する() -> None:
    with pytest.raises(EventNotIdentifiedError):
        ResearchSufficiencyPolicy.ensure(identified=False, verified_source_count=0)


def test_特定できても確認できた資料が0件なら資料不足になる() -> None:
    with pytest.raises(InsufficientSourcesError):
        ResearchSufficiencyPolicy.ensure(identified=True, verified_source_count=0)


def test_必要な資料数は1件() -> None:
    assert ResearchSufficiencyPolicy.MIN_SOURCES == 1
