"""手動編集のエンドポイント（functional-design.md 8.7節）."""

from uuid import UUID

from fastapi import APIRouter, Request

from kawaraban_maker.application.dto.edit_requests import EditRequest
from kawaraban_maker.presentation.api.schemas.work_schemas import EditBody, WorkVersionResponse
from kawaraban_maker.presentation.api.services import WorkServices

router = APIRouter(prefix="/api/works", tags=["edits"])


@router.post("/{work_id}/versions/{number}/edits", status_code=201)
async def edit_version(
    work_id: UUID, number: int, body: EditBody, request: Request
) -> WorkVersionResponse:
    """見出し・本文・発行元・発行日の表記を書き換えた新しいバージョンを保存する（201）.

    組版を待つため async def にする（SQLite・ファイルの読み書きは短い）。
    """
    services: WorkServices = request.app.state.work_services
    use_case = services.edit_version
    assert use_case is not None  # 登録時に確認済み
    view = await use_case.execute(
        EditRequest(
            work_id,
            number,
            title=body.title,
            headline=body.headline,
            body=body.body,
            publisher=body.publisher,
            issue_date_text=body.issue_date_text,
        )
    )
    return WorkVersionResponse.of(view)
