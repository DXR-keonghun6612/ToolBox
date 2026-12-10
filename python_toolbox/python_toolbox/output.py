"""출력 도우미 - 터미널에 찍는 글의 폭, 정렬, 진행 표시. 다른 모듈을 모름."""

from __future__ import annotations
from typing import (Tuple, Literal)

from os import get_terminal_size


class String():
    """String formatting helpers for CLI-oriented output."""
    @staticmethod
    def Count_auto_align(
        value: int, max_count: int, is_right: bool = True, fill: str = "0"
    ):
        """Builds a counter string with automatic width alignment.

        Args:
            value: Current counter value.
            max_count: Maximum counter value used to determine width.
            is_right: Whether to right-align the current value.
            fill: Fill character used for padding.

        Returns:
            A string such as ``"003/100"``.
        """
        if is_right:
            return f"{str(value).rjust(len(str(max_count)), fill)}/{max_count}"
        return f"{str(value).ljust(len(str(max_count)), fill)}/{max_count}"

    @staticmethod
    def Str_adjust(
        text: str,
        max_length: int,
        fill: str = " ",
        align: Literal["l", "c", "r"] = "r"
    ) -> Tuple[int, str]:
        """Pads a string to a target display width.

        Multibyte characters are treated as width ``2`` with a simple
        heuristic intended for terminal output.

        Args:
            text: Input text.
            max_length: Target display width.
            fill: Padding character.
            align: Alignment direction. One of ``"l"``, ``"c"``, or ``"r"``.

        Returns:
            A tuple of ``(overflow, adjusted_text)``.
        """
        visual_width = 0
        for char in text:
            if char.encode().isalpha() != char.isalpha():
                visual_width += 2
            else:
                visual_width += 1

        padding_size = max_length - visual_width
        if padding_size < 0:
            return -padding_size, text

        if align == "l":
            return 0, text + fill * padding_size
        if align == "c":
            left_padding = padding_size // 2
            right_padding = padding_size - left_padding
            return 0, fill * left_padding + text + fill * right_padding
        return 0, fill * padding_size + text

    @staticmethod
    def Progress_bar(
        iteration: int, total: int,
        prefix: str = '', suffix: str = '',
        decimals: int = 1, fill: str = '█'
    ):
        """Prints a terminal progress bar in-place.

        Args:
            iteration: Current step.
            total: Total number of steps.
            prefix: Text shown before the bar.
            suffix: Text shown after the bar.
            decimals: Decimal precision for the percentage.
            fill: Fill character used inside the bar.
        """
        _percentage = iteration / float(total)
        _str_p = ("{0:." + str(decimals) + "f}").format(100 * _percentage)

        _bias = len(prefix + _str_p + suffix) + 6
        _bar_l = get_terminal_size().columns - _bias
        _fill_l = round(_bar_l * _percentage)
        _str_b = fill * _fill_l + '-' * (_bar_l - _fill_l)

        print(f'\r{prefix} |{_str_b}| {_str_p}% {suffix}', end="\r")
        if iteration == total:
            print()
