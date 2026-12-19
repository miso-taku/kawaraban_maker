"""プロンプト本文の読み込み.

プロンプトは `prompts/{役割}/{版}.md` に置き、`<!-- section:名前 -->` で節に分ける。
内容を変えたら版の番号を上げ、古いファイルは消さない（過去の作品の生成設定から参照されるため）。
"""

import re
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent
_SAFE_NAME = re.compile(r"^[A-Za-z0-9_]+$")
_SECTION_MARK = re.compile(r"^<!--\s*section:(\w+)\s*-->\s*$", re.MULTILINE)


class PromptNotFoundError(Exception):
    """指定した役割・版・節のプロンプトがない."""


def load_prompt(role: str, version: str, section: str) -> str:
    """プロンプトの1節を読み込む.

    Raises:
        PromptNotFoundError: 役割・版・節のいずれかが存在しない（パスを含む名前も拒否する）。
    """
    if not all(_SAFE_NAME.match(name) for name in (role, version, section)):
        raise PromptNotFoundError(f"プロンプトの指定が不正です: {role}/{version}/{section}")
    path = PROMPTS_DIR / role / f"{version}.md"
    if not path.is_file():
        raise PromptNotFoundError(f"プロンプトがありません: {role}/{version}")
    text = path.read_text(encoding="utf-8")
    marks = list(_SECTION_MARK.finditer(text))
    for index, mark in enumerate(marks):
        if mark.group(1) == section:
            end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
            return text[mark.end() : end].strip()
    raise PromptNotFoundError(f"プロンプトに節がありません: {role}/{version}/{section}")
