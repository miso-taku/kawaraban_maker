"""編集方針をプロンプトの入力にする（記者・絵師が共有する）."""

from kawaraban_maker.domain.models.generation_job.editorial_plan import EditorialPlan
from kawaraban_maker.infrastructure.ai.prompts.research_prompt import escape_text


def render_plan(plan: EditorialPlan, include_direction: bool = False) -> str:
    """編集方針を区切りタグつきの文章にする. 挿絵の構図方針は include_direction のときだけ含める."""
    facts = "\n".join(f"- {escape_text(fact)}" for fact in plan.key_facts)
    direction = ""
    if include_direction and plan.illustration_direction is not None:
        direction = (
            f"<illustration_direction>{escape_text(plan.illustration_direction)}"
            "</illustration_direction>\n"
        )
    return (
        f"<editorial_plan>\n<angle>{escape_text(plan.angle)}</angle>\n"
        f"<key_facts>\n{facts}\n</key_facts>\n{direction}</editorial_plan>"
    )
