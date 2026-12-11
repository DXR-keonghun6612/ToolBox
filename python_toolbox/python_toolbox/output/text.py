"""터미널 글 - 화면 폭 맞춤, 진행 막대. 다른 모듈을 모름."""
from __future__ import annotations

import unicodedata
from typing import Any, Literal

from tqdm import tqdm


def Str_adjust(
    text: str, max_length: int, fill: str = " ", align: Literal["l", "c", "r"] = "r"
) -> tuple[int, str]:
    """글을 화면 폭 `max_length` 에 맞춰 채움.

    터미널에서 두 칸을 차지하는 글자(한글, 한자, 가나 등)는 폭 2.

    Args:
        text: 글.
        max_length: 맞출 화면 폭.
        fill: 채울 글자.
        align: `"l"` 왼쪽, `"c"` 가운데(남는 한 칸은 오른쪽), `"r"` 오른쪽.

    Returns:
        `(넘친 폭, 맞춘 글)` - 넘치면 글은 그대로.
    """
    _width = sum(2 if unicodedata.east_asian_width(_c) in ("W", "F") else 1 for _c in text)
    if _width > max_length:
        return _width - max_length, text
    _length = max_length - (_width - len(text))
    return 0, {"l": text.ljust, "c": text.center, "r": text.rjust}[align](_length, fill)


def Progress_bar(total: int | None = None, desc: str = "", **kwarg: Any) -> tqdm:
    """진행 막대 - toolbox 기본값의 `tqdm`. `update` 로 진행, `with` 나 `close` 로 끝냄.

    기본값 - 터미널 폭을 따라감, 터미널이 아니면(로그 파일, pipe) 그리지 않음. 막대가 도는 동안 logging 을 찍으면
    `tqdm.contrib.logging.logging_redirect_tqdm` 안에서.

    Args:
        total: 전체 단계 수. 모르면 None.
        desc: 막대 앞 글.
        **kwarg: `tqdm` 의 나머지 인자 - 기본값도 덮음.
    """
    return tqdm(total=total, desc=desc, **{"dynamic_ncols": True, "disable": None, **kwarg})
