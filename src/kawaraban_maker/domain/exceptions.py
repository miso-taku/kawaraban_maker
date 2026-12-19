"""ドメイン例外.

値オブジェクトの入力検証は ValueError、集約の操作のビジネスルール違反は DomainError 派生で表す。
"""


class DomainError(Exception):
    """ビジネスルール違反を表す基底例外."""


class VersionNotFoundError(DomainError):
    """指定した番号のバージョンが作品に存在しない."""


class ElementNotInMediumError(DomainError):
    """媒体仕様にない構成要素を扱おうとした（立て札の挿絵を再生成する等）."""


class InvalidJobTransitionError(DomainError):
    """許可されていない生成ジョブの状態遷移（内部エラー）."""


class GenerationAlreadyRunningError(DomainError):
    """実行中の生成ジョブがあるのに生成を始めようとした（同時生成は1件: NFR-15）."""


class AssetNotFoundError(DomainError):
    """指定した識別子の画像素材が保存されていない."""


class EventNotIdentifiedError(DomainError):
    """入力された出来事を資料で特定できない（FR-010）."""


class InsufficientSourcesError(DomainError):
    """出来事を裏付ける最低限の資料がない（TBD-05）."""
