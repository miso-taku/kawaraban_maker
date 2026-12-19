"""絵師の出力 → 画像生成指示の変換."""

from kawaraban_maker.domain.services.image_prompt_policy import ImagePromptPolicy
from kawaraban_maker.infrastructure.ai.mappers.errors import MalformedOutputError
from kawaraban_maker.infrastructure.ai.schemas.illustrator_output import IllustratorOutput


def map_image_prompt(output: IllustratorOutput) -> str:
    """必須の文言（木版画風・文字を描かない）を補った画像生成指示を返す.

    Raises:
        MalformedOutputError: 画像生成指示が空の場合。
    """
    try:
        return ImagePromptPolicy.compose(output.prompt)
    except ValueError as error:
        raise MalformedOutputError(str(error)) from error
