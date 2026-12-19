"""UC-06 手動で編集する.

AIを呼ばないため、ジョブを作らずに同期的（組版の完了まで）に新バージョンを保存する。
考証は実行しない（FR-308 は P1）。
"""

import asyncio

from kawaraban_maker.application.dto.edit_requests import EditRequest
from kawaraban_maker.application.dto.work_views import WorkVersionView
from kawaraban_maker.application.errors import FieldError, InvalidInputError, LayoutOverflowError
from kawaraban_maker.application.ports.clock import Clock
from kawaraban_maker.application.ports.typesetter import TypesetRequest, Typesetter
from kawaraban_maker.application.usecases._find_work import find_work
from kawaraban_maker.domain.exceptions import GenerationAlreadyRunningError
from kawaraban_maker.domain.models.shared.medium import ElementKind
from kawaraban_maker.domain.models.shared.publisher import Publisher
from kawaraban_maker.domain.models.work.claim import Claim, ClaimKind
from kawaraban_maker.domain.models.work.image_asset import AssetKind, AssetOrigin
from kawaraban_maker.domain.models.work.version import Version
from kawaraban_maker.domain.models.work.version_draft import ElementChanges, VersionDraft
from kawaraban_maker.domain.models.work.version_origin import VersionOriginKind
from kawaraban_maker.domain.models.work.work import Work
from kawaraban_maker.domain.repositories.asset_store import AssetStore
from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from kawaraban_maker.domain.repositories.work_repository import WorkRepository
from kawaraban_maker.domain.services.font_scale_policy import FontScaleAction
from kawaraban_maker.domain.services.generation_concurrency_policy import (
    GenerationConcurrencyPolicy,
)
from kawaraban_maker.domain.services.version_draft_factory import VersionDraftFactory

USER_EDIT_NOTE = "ユーザーによる編集"
NO_CHANGES_MESSAGE = "変更する項目を1つ以上指定してください"

_TEXT_FIELDS = (
    ("title", ElementKind.TITLE),
    ("headline", ElementKind.HEADLINE),
    ("body", ElementKind.BODY),
)


class EditVersionManually:
    """見出し・本文などを利用者が書き換え、組版し直して新バージョンとして保存する.

    作品の保存が競合しないよう、編集は1件ずつ処理し、別の生成が実行中のときは編集しない。
    """

    def __init__(
        self,
        works: WorkRepository,
        jobs: GenerationJobRepository,
        assets: AssetStore,
        typesetter: Typesetter,
        clock: Clock,
        factory: VersionDraftFactory | None = None,
        policy: GenerationConcurrencyPolicy | None = None,
    ) -> None:
        self._works = works
        self._jobs = jobs
        self._assets = assets
        self._typesetter = typesetter
        self._clock = clock
        self._factory = factory or VersionDraftFactory()
        self._policy = policy or GenerationConcurrencyPolicy()
        self._lock = asyncio.Lock()

    async def execute(self, request: EditRequest) -> WorkVersionView:
        """新しいバージョンを保存して、その内容を返す.

        Raises:
            InvalidInputError: 変更項目がない、または入力が不正な場合.
            ElementNotInMediumError: 媒体にない構成要素（立て札の見出し）を変更する場合.
            WorkNotFoundError / VersionNotFoundError: 作品・バージョンがない場合.
            GenerationAlreadyRunningError: 別の生成が実行中の場合.
            LayoutOverflowError: 組版で枠に収まらない場合（保存しない）.
            TypesettingError: 組版の失敗.
        """
        async with self._lock:
            self._policy.ensure_can_start(self._jobs.find_active())
            work = find_work(self._works, request.work_id)
            base = work.version(request.number)
            changes = _changes(base, request)
            draft = self._factory.derive(base, changes, VersionOriginKind.MANUAL_EDIT)
            expected = work.latest_version.number
            draft = await self._render(draft)
            work = self._reload_unchanged(work, expected)
            version = work.add_version(base.number, draft, self._clock.now())
            self._works.save(work)
            return WorkVersionView.of(work, version)

    def _reload_unchanged(self, work: Work, expected: int) -> Work:
        """組版のあいだに作品が更新されていたら、上書きしないよう拒否する（楽観的な競合検出）."""
        latest = find_work(self._works, work.id)
        if latest.latest_version.number != expected:
            raise GenerationAlreadyRunningError("作品が更新されました。もう一度編集してください")
        return latest

    async def _render(self, draft: VersionDraft) -> VersionDraft:
        result = await self._typesetter.typeset(
            TypesetRequest(
                article=draft.article,
                publisher=draft.publisher,
                issue_date_text=draft.issue_date.display_text,
                background=draft.assets.background,
                illustration=draft.assets.illustration,
            )
        )
        if result.decision.action is FontScaleAction.SHORTEN:
            raise LayoutOverflowError(result.decision.elements_to_shorten)
        composite = self._assets.put(
            result.composite_png, AssetKind.COMPOSITE, AssetOrigin.RENDERED
        )
        thumbnail = self._assets.put(
            result.thumbnail_png, AssetKind.THUMBNAIL, AssetOrigin.RENDERED
        )
        return draft.with_rendered(composite, thumbnail)


def _changes(base: Version, request: EditRequest) -> ElementChanges:
    """入力を検証して構成要素の変更内容にする. 値の誤りは項目ごとにまとめて返す."""
    errors: list[FieldError] = []
    texts: dict[str, str] = {}
    for field, element in _TEXT_FIELDS:
        text = getattr(request, field)
        if text is None:
            continue
        try:
            base.article.replace_element(
                element, text
            )  # 文字数・必須の検証（媒体にない要素は例外）
        except ValueError as error:
            errors.append(FieldError(field, str(error)))
        else:
            texts[field] = text
    publisher = _parse(errors, "publisher", request.publisher, Publisher)
    issue_text = _issue_date_text(errors, base, request.issue_date_text)
    if errors:
        raise InvalidInputError(errors)
    claims = tuple(
        Claim(texts[field], ClaimKind.FICTION, element, note=USER_EDIT_NOTE)
        for field, element in _TEXT_FIELDS
        if field in texts
    )
    if not (texts or publisher or issue_text):
        raise InvalidInputError([FieldError("changes", NO_CHANGES_MESSAGE)])
    return ElementChanges(
        title=texts.get("title"),
        headline=texts.get("headline"),
        body=texts.get("body"),
        publisher=publisher,
        issue_date_text=issue_text,
        claims=claims,
    )


def _parse(errors: list[FieldError], field: str, value: str | None, build: type[Publisher]):  # type: ignore[no-untyped-def]
    if value is None:
        return None
    try:
        return build(value)
    except ValueError as error:
        errors.append(FieldError(field, str(error)))
        return None


def _issue_date_text(errors: list[FieldError], base: Version, value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return base.issue_date.with_display_text(value).display_text
    except ValueError as error:
        errors.append(FieldError("issue_date_text", str(error)))
        return None
