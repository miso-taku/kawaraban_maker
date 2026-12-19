"""生成ジョブの種類・状態・工程."""

from enum import Enum

from kawaraban_maker.domain.models.shared.medium import ElementKind

_TEXT_ELEMENTS = frozenset({ElementKind.TITLE, ElementKind.HEADLINE, ElementKind.BODY})
_IMAGE_ELEMENTS = frozenset({ElementKind.BACKGROUND, ElementKind.ILLUSTRATION})


class JobKind(Enum):
    """生成ジョブの種類."""

    NEW_WORK = "new_work"  # 新規生成（F-01）
    TEXT_REGENERATION = "text_regeneration"  # 文章の部分再生成（FR-301）
    IMAGE_REGENERATION = "image_regeneration"  # 画像の部分再生成（FR-302）

    @property
    def is_regeneration(self) -> bool:
        return self is not JobKind.NEW_WORK

    @property
    def target_kinds(self) -> frozenset[ElementKind]:
        """部分再生成で対象にできる構成要素. 新規生成は空."""
        if self is JobKind.TEXT_REGENERATION:
            return _TEXT_ELEMENTS
        if self is JobKind.IMAGE_REGENERATION:
            return _IMAGE_ELEMENTS
        return frozenset()


class JobStatus(Enum):
    """生成ジョブの状態（glossary.md 3.1節）."""

    QUEUED = "queued"  # 受付済み
    RUNNING = "running"  # 実行中
    CANCEL_REQUESTED = "cancel_requested"  # キャンセル要求済み（P1）
    SUCCEEDED = "succeeded"  # 完了（バージョン保存済み）
    FAILED = "failed"  # 失敗
    CANCELLED = "cancelled"  # キャンセル済み（P1）

    @property
    def is_active(self) -> bool:
        """進行中（受付済み・実行中・キャンセル要求済み）か. 同時生成ポリシーが数える."""
        return self in (JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.CANCEL_REQUESTED)

    @property
    def is_finished(self) -> bool:
        """終了した（完了・失敗・キャンセル済み）か. 終了したジョブは変更しない."""
        return not self.is_active


class JobStep(Enum):
    """生成ジョブの工程（glossary.md 3.2節）."""

    RESEARCHING = "researching"  # 歴史調査
    PLANNING = "planning"  # 編集方針
    WRITING = "writing"  # 記事執筆
    ILLUSTRATING = "illustrating"  # 背景・挿絵生成
    REVIEWING = "reviewing"  # 歴史考証
    REVISING = "revising"  # 対象箇所の修正
    TYPESETTING = "typesetting"  # 組版・出力確認
    SAVING = "saving"  # 保存
