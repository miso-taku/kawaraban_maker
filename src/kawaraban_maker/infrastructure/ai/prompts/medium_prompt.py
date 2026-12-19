"""媒体仕様をプロンプトの入力にする."""

from kawaraban_maker.domain.models.shared.medium import LengthRange, Medium, MediumSpec

_NAMES = {
    Medium.KAWARABAN: "瓦版（庶民向けの報道）",
    Medium.TATEFUDA: "立て札（公的な告知を模した創作）",
}


def _range(length: LengthRange) -> str:
    return f"{length.minimum}〜{length.maximum}字"


def render_medium(medium: Medium) -> str:
    """媒体と、その構成要素・文字数の目安を文章にする."""
    spec = MediumSpec.of(medium)
    headline = (
        f"見出し{_range(spec.headline_length)}"
        if spec.headline_length is not None
        else "見出しなし"
    )
    illustration = "挿絵あり" if spec.has_illustration else "挿絵なし"
    return (
        f"<medium>{medium.value}</medium>\n"
        f"<medium_spec>{_NAMES[medium]}: 表題{_range(spec.title_length)}、{headline}、"
        f"本文{_range(spec.body_length)}、{illustration}</medium_spec>"
    )
