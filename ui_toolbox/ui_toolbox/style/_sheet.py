"""style 객체 -> QSS. style 객체는 `selector -> 속성 맵`.

- 덮기 - 받은 것 위에 node 의 것, 같은 selector 의 같은 속성은 node 의 것
- selector 의 맨 이름이 node key 면 `#key`
"""

from __future__ import annotations

import re
from typing import Any

__all__ = ["Cascade", "Key_names", "Sheet"]

#: style selector 의 맨 이름.
_NAME = re.compile(r"[^\W\d]\w*")


def Cascade(up: dict, own: Any, where: str) -> dict:
    """받은 style 위에 node 의 것을 덮은 사본.

    Raises:
        TypeError: style 이 `selector -> 속성 맵` 이 아닐 때.
    """
    if not isinstance(own, dict):
        raise TypeError(f"{where}.style: expected selector -> property map - got {type(own).__name__}")
    _out = {_s: dict(_p) for _s, _p in up.items()}
    for _sel, _props in own.items():
        if not isinstance(_sel, str) or not isinstance(_props, dict):
            raise TypeError(f"{where}.style.{_sel}: expected property map - got {_props!r}")
        _out[_sel] = {**_out.get(_sel, {}), **_props}
    return _out


def _split(text: str) -> list[str]:
    """selector 글자 -> `[단순 selector, 가르는 글자, 단순 selector, ...]`.

    공백, `,`, `>`, `+`, `~` 로 가름. `[]`, `()`, 따옴표 안은 안 가름.
    """
    _out: list[str] = []
    _piece = ""
    _depth = 0
    _quote = ""
    for _ch in text:
        if _quote:
            _quote = "" if _ch == _quote else _quote
        elif _ch in "\"'":
            _quote = _ch
        elif _ch in "[(":
            _depth += 1
        elif _ch in "])":
            _depth -= 1
        elif _depth == 0 and (_ch.isspace() or _ch in ",>+~"):
            _out += [_piece, _ch]
            _piece = ""
            continue
        _piece += _ch
    _out.append(_piece)
    return _out


def _key_name(piece: str, keys: set[str]) -> str | None:
    """단순 selector 의 맨 이름이 node key 면 그 이름."""
    _m = _NAME.match(piece)
    return _m.group() if _m is not None and _m.group() in keys else None


def Key_names(style: dict, keys: set[str]) -> set[str]:
    """style 의 selector 에서 node key 로 쓰인 맨 이름."""
    return {_n for _sel in style for _p in _split(_sel)[::2] if (_n := _key_name(_p, keys)) is not None}


def Sheet(style: dict, keys: set[str]) -> str:
    """style 객체 -> QSS. 단순 selector 의 맨 이름이 `keys` 에 있으면 `#key`."""
    return "\n".join(
        f"{''.join(_p if _i % 2 else ('#' + _p if _key_name(_p, keys) else _p) for _i, _p in enumerate(_split(_sel)))}"
        f" {{ {' '.join(f'{_k}: {_v};' for _k, _v in _props.items())} }}"
        for _sel, _props in style.items())
