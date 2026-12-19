"""生成ジョブリポジトリの契約テスト.

実装ごとにこのクラスを継承し、`repository` フィクスチャで実装を渡す
（インメモリ実装はここ、SQLite実装はR-05の結合テストで使う）。
"""

from datetime import timedelta
from uuid import uuid4

import pytest

from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.generation_job.job_status import JobStatus, JobStep
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from tests.fakes.builders import (
    FIXED_NOW,
    a_failure_reason,
    a_regeneration_job,
    a_settings,
    a_usage,
)


def _job_created_at(minutes: int) -> GenerationJob:
    return GenerationJob.create_new_work(a_settings(), FIXED_NOW + timedelta(minutes=minutes))


class GenerationJobRepositoryContract:
    @pytest.fixture
    def repository(self) -> GenerationJobRepository:
        raise NotImplementedError

    def test_未登録の識別子の場合Noneを返す(self, repository: GenerationJobRepository) -> None:
        assert repository.find_by_id(uuid4()) is None

    def test_保存したジョブをすべての属性とともに取得できる(
        self, repository: GenerationJobRepository
    ) -> None:
        job = a_regeneration_job()
        job.start(FIXED_NOW)
        job.enter_step(JobStep.WRITING)
        job.record_usage(a_usage())

        repository.save(job)
        found = repository.find_by_id(job.id)

        assert found == job
        assert found is not None
        assert found.kind is job.kind
        assert found.settings == job.settings
        assert found.work_id == job.work_id
        assert found.base_version_id == job.base_version_id
        assert found.target_elements == job.target_elements
        assert found.status is JobStatus.RUNNING
        assert found.current_step is JobStep.WRITING
        assert found.usages == (a_usage(),)
        assert found.started_at == FIXED_NOW

    def test_状態を変えて保存し直すと更新後のジョブを取得できる(
        self, repository: GenerationJobRepository
    ) -> None:
        job = _job_created_at(0)
        repository.save(job)

        job.fail(a_failure_reason(None), FIXED_NOW)
        repository.save(job)
        found = repository.find_by_id(job.id)

        assert found is not None
        assert found.status is JobStatus.FAILED
        assert found.failure == a_failure_reason(None)
        assert found.finished_at == FIXED_NOW

    def test_保存後に変更しても保存し直すまで反映されない(
        self, repository: GenerationJobRepository
    ) -> None:
        job = _job_created_at(0)
        repository.save(job)

        job.start(FIXED_NOW)
        found = repository.find_by_id(job.id)

        assert found is not None
        assert found.status is JobStatus.QUEUED

    def test_取得したジョブを変更しても保存し直すまで反映されない(
        self, repository: GenerationJobRepository
    ) -> None:
        job = _job_created_at(0)
        repository.save(job)

        found = repository.find_by_id(job.id)
        assert found is not None
        found.start(FIXED_NOW)

        again = repository.find_by_id(job.id)
        assert again is not None
        assert again.status is JobStatus.QUEUED

    def test_進行中のジョブだけを作成日時の昇順で返す(
        self, repository: GenerationJobRepository
    ) -> None:
        queued = _job_created_at(3)
        running = _job_created_at(1)
        running.start(FIXED_NOW)
        cancel_requested = _job_created_at(2)
        cancel_requested.start(FIXED_NOW)
        cancel_requested.request_cancel()
        failed = _job_created_at(0)
        failed.fail(a_failure_reason(None), FIXED_NOW)
        for job in (queued, running, cancel_requested, failed):
            repository.save(job)

        assert repository.find_active() == [running, cancel_requested, queued]

    def test_進行中のジョブがなければ空のリストを返す(
        self, repository: GenerationJobRepository
    ) -> None:
        assert repository.find_active() == []
