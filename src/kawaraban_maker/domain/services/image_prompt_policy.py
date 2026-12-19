"""画像生成指示の必須文言."""

from typing import ClassVar

_SENTENCE_ENDS = ("。", "！", "？", "!", "?", ".")


class ImagePromptPolicy:
    """画像生成指示に必ず含める文言を保証する（FR-201, FR-209）.

    デザインは題材の時代・地域にかかわらず江戸時代風とし、重要な文字はプログラムで合成するため、
    画像には文字・記号・印章を描かせない。AIが書いた指示に足りない文言は末尾に補う。
    """

    STYLE: ClassVar[str] = "江戸時代の木版画風"
    NO_TEXT: ClassVar[str] = "文字・記号・印章を描かない"

    @classmethod
    def compose(cls, prompt: str) -> str:
        """必須の文言を満たした画像生成指示を返す.

        Raises:
            ValueError: 画像生成指示が空の場合。
        """
        text = prompt.strip()
        if not text:
            raise ValueError("画像生成指示は必須です")
        if cls.STYLE not in text:
            text = f"{cls._terminated(text)}{cls.STYLE}に描く"
        if cls.NO_TEXT not in text:
            text = f"{cls._terminated(text)}{cls.NO_TEXT}"
        return cls._terminated(text)

    @staticmethod
    def _terminated(text: str) -> str:
        """文末が句点などで終わっていなければ、句点を足す."""
        return text if text.endswith(_SENTENCE_ENDS) else text + "。"
