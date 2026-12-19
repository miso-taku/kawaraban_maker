"""APIが使うユースケースの組."""

from dataclasses import dataclass

from kawaraban_maker.application.usecases.download_finished_image import DownloadFinishedImage
from kawaraban_maker.application.usecases.edit_version_manually import EditVersionManually
from kawaraban_maker.application.usecases.get_active_generation_job import (
    GetActiveGenerationJob,
)
from kawaraban_maker.application.usecases.get_asset import GetAsset
from kawaraban_maker.application.usecases.get_generation_job import GetGenerationJob
from kawaraban_maker.application.usecases.get_historical_commentary import (
    GetHistoricalCommentary,
)
from kawaraban_maker.application.usecases.get_work import GetWork
from kawaraban_maker.application.usecases.get_work_version import GetWorkVersion
from kawaraban_maker.application.usecases.list_works import ListWorks
from kawaraban_maker.application.usecases.start_new_work_generation import (
    StartNewWorkGeneration,
)
from kawaraban_maker.application.usecases.start_regeneration import StartRegeneration


@dataclass(frozen=True)
class GenerationServices:
    """生成ジョブAPIのユースケース. Composition Root が組み立てて渡す."""

    start_new_work: StartNewWorkGeneration
    start_regeneration: StartRegeneration
    get_job: GetGenerationJob
    get_active_job: GetActiveGenerationJob


@dataclass(frozen=True)
class WorkServices:
    """作品閲覧APIのユースケース. Composition Root が組み立てて渡す."""

    list_works: ListWorks
    get_work: GetWork
    get_version: GetWorkVersion
    get_commentary: GetHistoricalCommentary
    download_image: DownloadFinishedImage
    get_asset: GetAsset
    edit_version: EditVersionManually | None = None
