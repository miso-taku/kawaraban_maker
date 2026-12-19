"""Pydantic Graph による生成ワークフロー."""

from pydantic_graph.graph import Graph

from kawaraban_maker.application.ports.generation_workflow import GenerationWorkflow
from kawaraban_maker.domain.models.generation_job.generation_job import GenerationJob
from kawaraban_maker.domain.models.work.version_draft import VersionDraft
from kawaraban_maker.infrastructure.workflow.nodes import (
    Compose,
    Plan,
    Research,
    Review,
    Revise,
    Typeset,
)
from kawaraban_maker.infrastructure.workflow.regeneration import Regenerator
from kawaraban_maker.infrastructure.workflow.state import GenerationState, WorkflowDeps

__all__ = ["PydanticGraphWorkflow", "WorkflowDeps"]

_GRAPH: Graph[GenerationState, WorkflowDeps, VersionDraft] = Graph(
    nodes=[Research, Plan, Compose, Review, Revise, Typeset], name="new_work"
)


class PydanticGraphWorkflow(GenerationWorkflow):
    """新規生成は 調査 → 方針 → 記事・挿絵 → 考証（⇄ 修正）→ 組版（⇄ 短縮）の順に進める."""

    def __init__(self, deps: WorkflowDeps) -> None:
        self._deps = deps

    async def run(self, job: GenerationJob) -> VersionDraft:
        if job.kind.is_regeneration:
            return await Regenerator(self._deps).run(job)
        result = await _GRAPH.run(Research(), state=GenerationState(job), deps=self._deps)
        return result.output
