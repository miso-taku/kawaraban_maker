"""作品リポジトリの契約テスト.

実装ごとにこのクラスを継承し、`repository` フィクスチャで実装を渡す
（インメモリ実装はここ、SQLite実装はR-05の結合テストで使う）。
"""

from uuid import uuid4

import pytest

from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.work.image_asset import AssetKind
from kawaraban_maker.domain.models.work.version_draft import ElementChanges
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.repositories.work_repository import WorkRepository
from kawaraban_maker.domain.services.version_draft_factory import VersionDraftFactory
from tests.fakes.builders import FIXED_NOW, KAWARABAN_BODY, a_work, an_asset


class WorkRepositoryContract:
    @pytest.fixture
    def repository(self) -> WorkRepository:
        raise NotImplementedError

    def test_未登録の識別子の場合Noneを返す(self, repository: WorkRepository) -> None:
        assert repository.find_by_id(uuid4()) is None

    def test_保存した作品を取得できる(self, repository: WorkRepository) -> None:
        work = a_work()

        repository.save(work)
        found = repository.find_by_id(work.id)

        assert found == work
        assert found is not None
        assert found.versions == work.versions
        assert found.latest_version.draft == work.latest_version.draft

    def test_バージョンを追加して保存し直すと追加後の作品を取得できる(
        self, repository: WorkRepository
    ) -> None:
        work = a_work()
        repository.save(work)
        draft = VersionDraftFactory().derive(
            work.latest_version,
            ElementChanges(body=KAWARABAN_BODY[:-1]),
            VersionOriginKind.MANUAL_EDIT,
        )
        work.add_version(
            1,
            draft.with_rendered(an_asset(AssetKind.COMPOSITE), an_asset(AssetKind.THUMBNAIL)),
            FIXED_NOW,
        )

        repository.save(work)
        found = repository.find_by_id(work.id)

        assert found is not None
        assert [v.number for v in found.versions] == [1, 2]
        assert found.version(2).origin.changed_elements == frozenset({ElementKind.BODY})

    def test_削除した作品は取得できない(self, repository: WorkRepository) -> None:
        work = a_work()
        repository.save(work)

        repository.delete(work.id)

        assert repository.find_by_id(work.id) is None

    def test_存在しない識別子の削除はエラーにしない(self, repository: WorkRepository) -> None:
        repository.delete(uuid4())

    def test_取得した作品を変更しても保存するまで反映されない(
        self, repository: WorkRepository
    ) -> None:
        repository.save(a_work())
        work = a_work()
        repository.save(work)
        found = repository.find_by_id(work.id)
        assert found is not None
        draft = (
            VersionDraftFactory()
            .derive(
                found.latest_version,
                ElementChanges(body=KAWARABAN_BODY[:-1]),
                VersionOriginKind.MANUAL_EDIT,
            )
            .with_rendered(an_asset(AssetKind.COMPOSITE), an_asset(AssetKind.THUMBNAIL))
        )

        found.add_version(1, draft, FIXED_NOW)
        work.add_version(1, draft, FIXED_NOW)

        stored = repository.find_by_id(work.id)
        assert stored is not None
        assert len(stored.versions) == 1
