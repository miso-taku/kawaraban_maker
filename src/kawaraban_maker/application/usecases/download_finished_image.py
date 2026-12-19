"""UC-10 完成画像をダウンロードする."""

from uuid import UUID

from kawaraban_maker.application.usecases._find_work import find_work
from kawaraban_maker.domain.repositories.asset_store import AssetStore
from kawaraban_maker.domain.repositories.work_repository import WorkRepository


class DownloadFinishedImage:
    def __init__(self, works: WorkRepository, assets: AssetStore) -> None:
        self._works = works
        self._assets = assets

    def execute(self, work_id: UUID, number: int) -> bytes:
        """完成画像のPNGを返す.

        Raises:
            WorkNotFoundError: 作品がない場合.
            VersionNotFoundError: バージョンがない場合.
            AssetNotFoundError: 完成画像が保存されていない場合.
        """
        version = find_work(self._works, work_id).version(number)
        return self._assets.read(version.assets.composite.asset_id)
