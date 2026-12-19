"""編集長の出力 → EditorialPlan の変換."""

from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.domain.models.shared.medium import Medium, MediumSpec
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.schemas.editor_in_chief_output import EditorInChiefOutput


def map_editorial_plan(output: EditorInChiefOutput, medium: Medium) -> EditorialPlan:
    """出力から編集方針を作る. 挿絵のない媒体の構図方針は捨てる.

    Raises:
        MalformedOutputError: 方針として成り立たない（伝え方が空・事実がない・構図方針がない）。
    """
    facts = tuple(dict.fromkeys(fact.strip() for fact in output.key_facts if fact.strip()))
    direction = output.illustration_direction
    if not MediumSpec.of(medium).has_illustration:
        direction = None
    try:
        return EditorialPlan(medium, output.angle.strip(), facts, direction)
    except ValueError as error:
        raise MalformedOutputError(str(error)) from error
