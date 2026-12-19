"""マッパーの共通の例外."""


class MalformedOutputError(ValueError):
    """AIの出力が、ドメインの値として成り立たない（必須項目の欠落・不正な値など）."""
