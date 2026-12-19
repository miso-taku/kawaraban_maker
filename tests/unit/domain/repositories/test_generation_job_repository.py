"""生成ジョブリポジトリのインターフェースとインメモリ実装のテスト."""

import pytest

from kawaraban_maker.domain.repositories.generation_job_repository import (
    GenerationJobRepository,
)
from tests.fakes.in_memory_generation_job_repository import InMemoryGenerationJobRepository
from tests.unit.domain.repositories.generation_job_repository_contract import (
    GenerationJobRepositoryContract,
)


def test_抽象クラスは直接インスタンス化できない() -> None:
    with pytest.raises(TypeError):
        GenerationJobRepository()  # type: ignore[abstract]


class TestInMemoryGenerationJobRepository(GenerationJobRepositoryContract):
    @pytest.fixture
    def repository(self) -> GenerationJobRepository:
        return InMemoryGenerationJobRepository()
