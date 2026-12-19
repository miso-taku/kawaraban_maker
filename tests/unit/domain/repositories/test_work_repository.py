"""作品リポジトリのインターフェースとインメモリ実装のテスト."""

import pytest

from kawaraban_maker.domain.repositories.work_repository import WorkRepository
from tests.fakes.in_memory_work_repository import InMemoryWorkRepository
from tests.unit.domain.repositories.work_repository_contract import WorkRepositoryContract


def test_抽象クラスは直接インスタンス化できない() -> None:
    with pytest.raises(TypeError):
        WorkRepository()  # type: ignore[abstract]


class TestInMemoryWorkRepository(WorkRepositoryContract):
    @pytest.fixture
    def repository(self) -> WorkRepository:
        return InMemoryWorkRepository()
