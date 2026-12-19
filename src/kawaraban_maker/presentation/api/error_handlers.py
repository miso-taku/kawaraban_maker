"""例外を共通のエラー形式に変換するハンドラー."""

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from kawaraban_maker.application.errors import (
    InvalidInputError,
    JobNotFoundError,
    LayoutOverflowError,
    WorkNotFoundError,
)
from kawaraban_maker.application.ports.job_launcher import LauncherClosedError
from kawaraban_maker.domain.exceptions import (
    AssetNotFoundError,
    ElementNotInMediumError,
    GenerationAlreadyRunningError,
    VersionNotFoundError,
)
from kawaraban_maker.presentation.api.schemas.error_schemas import ErrorBody, ErrorResponse

logger = logging.getLogger(__name__)

INTERNAL_ERROR_MESSAGE = "予期しないエラーが発生しました"
INVALID_INPUT_MESSAGE = "入力内容が正しくありません"
ALREADY_RUNNING_MESSAGE = "別の生成が実行中です。完了してから再度お試しください。"
JOB_NOT_FOUND_MESSAGE = "ジョブが見つかりません"
WORK_NOT_FOUND_MESSAGE = "作品が見つかりません"
VERSION_NOT_FOUND_MESSAGE = "バージョンが見つかりません"
ELEMENT_NOT_IN_MEDIUM_MESSAGE = "この媒体にはその構成要素がありません"
LAYOUT_OVERFLOW_MESSAGE = "文章が枠に収まりません。短くしてください"
ASSET_NOT_FOUND_MESSAGE = "画像が見つかりません"
SHUTTING_DOWN_MESSAGE = "アプリを終了しています。起動し直してからお試しください。"
_HTTP_ERROR_CODES = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}


def error_response(
    status_code: int, code: str, message: str, details: dict[str, Any] | None = None
) -> JSONResponse:
    """共通のエラー形式のレスポンスを作る."""
    body = ErrorResponse(error=ErrorBody(code=code, message=message, details=details or {}))
    return JSONResponse(status_code=status_code, content=body.model_dump())


def _http_error_message(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "HTTPエラー"


async def handle_http_exception(request: Request, exc: Exception) -> JSONResponse:
    """HTTPException（未定義ルートの404等を含む）を共通形式にする."""
    if not isinstance(exc, StarletteHTTPException):  # pragma: no cover - 登録した型でのみ呼ばれる
        return await handle_unexpected_error(request, exc)
    code = _HTTP_ERROR_CODES.get(exc.status_code, f"HTTP_{exc.status_code}")
    response = error_response(exc.status_code, code, _http_error_message(exc.status_code))
    if exc.headers:
        response.headers.update(exc.headers)
    return response


async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    """入力検証エラーを400 INVALID_INPUTにする. 入力値そのものは返さない."""
    if not isinstance(exc, RequestValidationError):  # pragma: no cover - 登録した型でのみ呼ばれる
        return await handle_unexpected_error(request, exc)
    errors = [
        {"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
        for error in exc.errors()
    ]
    return error_response(400, "INVALID_INPUT", INVALID_INPUT_MESSAGE, {"errors": errors})


async def handle_invalid_input(request: Request, exc: Exception) -> JSONResponse:
    """ユースケースの入力検証エラーを400 INVALID_INPUTにする（フィールドごと）."""
    if not isinstance(exc, InvalidInputError):  # pragma: no cover - 登録した型でのみ呼ばれる
        return await handle_unexpected_error(request, exc)
    errors = [{"field": error.field, "message": error.message} for error in exc.errors]
    return error_response(400, "INVALID_INPUT", INVALID_INPUT_MESSAGE, {"errors": errors})


async def handle_already_running(request: Request, exc: Exception) -> JSONResponse:
    """同時生成の制限を409にする."""
    return error_response(409, "GENERATION_ALREADY_RUNNING", ALREADY_RUNNING_MESSAGE)


async def handle_job_not_found(request: Request, exc: Exception) -> JSONResponse:
    """ジョブがなければ404にする."""
    return error_response(404, "NOT_FOUND", JOB_NOT_FOUND_MESSAGE)


async def handle_work_not_found(request: Request, exc: Exception) -> JSONResponse:
    """作品がなければ404にする."""
    return error_response(404, "NOT_FOUND", WORK_NOT_FOUND_MESSAGE)


async def handle_version_not_found(request: Request, exc: Exception) -> JSONResponse:
    """バージョンがなければ404にする. 例外の文面は返さない."""
    return error_response(404, "NOT_FOUND", VERSION_NOT_FOUND_MESSAGE)


async def handle_asset_not_found(request: Request, exc: Exception) -> JSONResponse:
    """画像素材がなければ404にする. 例外の文面（識別子を含む）は返さない."""
    return error_response(404, "NOT_FOUND", ASSET_NOT_FOUND_MESSAGE)


async def handle_element_not_in_medium(request: Request, exc: Exception) -> JSONResponse:
    """媒体にない構成要素の指定を400にする（対象の項目は element）."""
    errors = [{"field": "element", "message": ELEMENT_NOT_IN_MEDIUM_MESSAGE}]
    return error_response(400, "INVALID_INPUT", INVALID_INPUT_MESSAGE, {"errors": errors})


async def handle_layout_overflow(request: Request, exc: Exception) -> JSONResponse:
    """文章が組版の枠に収まらなければ422にする（はみ出した構成要素を details.elements に入れる）."""
    if not isinstance(exc, LayoutOverflowError):  # pragma: no cover - 登録した型でのみ呼ばれる
        return await handle_unexpected_error(request, exc)
    elements = sorted(element.value for element in exc.elements)
    return error_response(422, "LAYOUT_OVERFLOW", LAYOUT_OVERFLOW_MESSAGE, {"elements": elements})


async def handle_launcher_closed(request: Request, exc: Exception) -> JSONResponse:
    """終了処理中に生成を開始しようとしたら503にする."""
    return error_response(503, "SERVICE_UNAVAILABLE", SHUTTING_DOWN_MESSAGE)


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    """想定外の例外を500にする. 詳細はログにのみ出す.

    トレースバックは Starlette が応答後に例外を再送出し、uvicorn がログに出すため、
    ここでは要約だけを出す（二重出力を避ける）。
    """
    logger.error("想定外のエラー: %s %s (%s)", request.method, request.url.path, type(exc).__name__)
    return error_response(500, "INTERNAL_ERROR", INTERNAL_ERROR_MESSAGE)


def register_error_handlers(app: FastAPI) -> None:
    """アプリにエラーハンドラーを登録する."""
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(InvalidInputError, handle_invalid_input)
    app.add_exception_handler(GenerationAlreadyRunningError, handle_already_running)
    app.add_exception_handler(JobNotFoundError, handle_job_not_found)
    app.add_exception_handler(WorkNotFoundError, handle_work_not_found)
    app.add_exception_handler(VersionNotFoundError, handle_version_not_found)
    app.add_exception_handler(AssetNotFoundError, handle_asset_not_found)
    app.add_exception_handler(ElementNotInMediumError, handle_element_not_in_medium)
    app.add_exception_handler(LayoutOverflowError, handle_layout_overflow)
    app.add_exception_handler(LauncherClosedError, handle_launcher_closed)
    app.add_exception_handler(Exception, handle_unexpected_error)
