"""アプリケーション層の例外のテスト."""

from kawaraban_maker.application.errors import (
    FieldError,
    InvalidInputError,
    JobNotFoundError,
    WorkNotFoundError,
)


def test_入力検証エラーはフィールドごとの内容を持つ() -> None:
    error = InvalidInputError([FieldError("event", "出来事を入力してください")])  # type: ignore[arg-type]

    assert error.errors == (FieldError("event", "出来事を入力してください"),)
    assert "入力" in str(error)


def test_ジョブがない例外() -> None:
    assert isinstance(JobNotFoundError("ジョブが見つかりません"), Exception)


def test_作品がない例外() -> None:
    assert isinstance(WorkNotFoundError("作品が見つかりません"), Exception)
