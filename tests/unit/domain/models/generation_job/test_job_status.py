"""生成ジョブの種類・状態・工程のテスト."""

import pytest

from kawaraban_maker.domain.models.generation_job.job_status import JobKind, JobStatus, JobStep
from kawaraban_maker.domain.models.shared.medium import ElementKind


class TestJobStatus:
    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (JobStatus.QUEUED, True),
            (JobStatus.RUNNING, True),
            (JobStatus.CANCEL_REQUESTED, True),
            (JobStatus.SUCCEEDED, False),
            (JobStatus.FAILED, False),
            (JobStatus.CANCELLED, False),
        ],
    )
    def test_受付済み_実行中_キャンセル要求済みが進行中になる(
        self, status: JobStatus, expected: bool
    ) -> None:
        assert status.is_active is expected

    @pytest.mark.parametrize("status", list(JobStatus))
    def test_進行中と終了したはちょうど一方だけが成り立つ(self, status: JobStatus) -> None:
        assert status.is_active is not status.is_finished

    def test_値は用語集の値と一致する(self) -> None:
        assert {status.value for status in JobStatus} == {
            "queued",
            "running",
            "cancel_requested",
            "succeeded",
            "failed",
            "cancelled",
        }


class TestJobKind:
    def test_新規生成は部分再生成ではなく対象にできる構成要素を持たない(self) -> None:
        assert JobKind.NEW_WORK.is_regeneration is False
        assert JobKind.NEW_WORK.target_kinds == frozenset()

    def test_文章の部分再生成は表題_見出し_本文を対象にできる(self) -> None:
        assert JobKind.TEXT_REGENERATION.is_regeneration is True
        assert JobKind.TEXT_REGENERATION.target_kinds == {
            ElementKind.TITLE,
            ElementKind.HEADLINE,
            ElementKind.BODY,
        }

    def test_画像の部分再生成は背景_挿絵を対象にできる(self) -> None:
        assert JobKind.IMAGE_REGENERATION.is_regeneration is True
        assert JobKind.IMAGE_REGENERATION.target_kinds == {
            ElementKind.BACKGROUND,
            ElementKind.ILLUSTRATION,
        }


def test_工程は用語集の8工程である() -> None:
    assert [step.value for step in JobStep] == [
        "researching",
        "planning",
        "writing",
        "illustrating",
        "reviewing",
        "revising",
        "typesetting",
        "saving",
    ]
