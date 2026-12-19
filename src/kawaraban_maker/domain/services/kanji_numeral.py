"""漢数字. 縦書きの作品の発行日に使う（functional-design.md 5.2節）."""

_DIGITS = "〇一二三四五六七八九"
_UNITS = ((1000, "千"), (100, "百"), (10, "十"))
_MAX_POSITIONAL = 9999


def to_positional_kanji(number: int) -> str:
    """位取りありの漢数字にする（元号の年・月・日）. 例: 22 → 二十二、1868 → 千八百六十八.

    「一十」「一百」「一千」とはせず「十」「百」「千」とする。

    Raises:
        ValueError: 1〜9999の範囲外の場合.
    """
    if not 1 <= number <= _MAX_POSITIONAL:
        raise ValueError(f"位取りありの漢数字は1〜{_MAX_POSITIONAL}で指定してください")
    text = ""
    rest = number
    for value, unit in _UNITS:
        count, rest = divmod(rest, value)
        if count:
            text += ("" if count == 1 else _DIGITS[count]) + unit
    return text + (_DIGITS[rest] if rest else "")


def to_digit_kanji(number: int) -> str:
    """位取りなしの漢数字にする（西暦・紀元前の年）. 例: 600 → 六〇〇.

    Raises:
        ValueError: 負の数の場合.
    """
    if number < 0:
        raise ValueError("位取りなしの漢数字は0以上で指定してください")
    return "".join(_DIGITS[int(digit)] for digit in str(number))
