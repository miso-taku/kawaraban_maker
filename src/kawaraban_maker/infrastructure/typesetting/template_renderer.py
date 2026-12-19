"""固定テンプレート（Jinja2）の描画."""

from collections.abc import Mapping
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from kawaraban_maker.application.ports.typesetter import TypesetRequest
from kawaraban_maker.domain.models.shared.medium import ElementKind

TEMPLATES_DIR = Path(__file__).parent / "templates"
# 作品上に必ず入れる表記（FR-210）. テンプレートの引数で変えられないよう、ここで固定する
AI_CREATION_NOTICE = "AIによる創作"


class TemplateRenderer:
    """媒体の固定テンプレートに記事・発行元・発行日・素材のURL・文字サイズの倍率を埋め込む.

    文字列は自動エスケープする（NFR-23）。素材は `/assets/{asset_id}` として参照し、
    実体はページのルーティングでローカルから返す。
    """

    def __init__(self, canvas_width: int, canvas_height: int) -> None:
        self._canvas_width = canvas_width
        self._canvas_height = canvas_height
        self._environment = Environment(
            loader=FileSystemLoader(TEMPLATES_DIR),
            autoescape=select_autoescape(["j2"], default_for_string=True, default=True),
            undefined=StrictUndefined,
            keep_trailing_newline=True,
        )

    def render(self, request: TypesetRequest, scales: Mapping[ElementKind, float]) -> str:
        """HTMLを返す. 倍率は要素ごとに小数2桁でCSS変数 --scale に渡す."""
        template = self._environment.get_template(f"{request.medium.value}.html.j2")
        return template.render(
            medium=request.medium.value,
            canvas_width=self._canvas_width,
            canvas_height=self._canvas_height,
            article=request.article,
            publisher=request.publisher.name,
            issue_date_text=request.issue_date_text,
            background_id=str(request.background.asset_id),
            illustration_id=(
                str(request.illustration.asset_id) if request.illustration is not None else None
            ),
            scales={element.value: f"{scale:.2f}" for element, scale in scales.items()},
            ai_notice=AI_CREATION_NOTICE,
        )
