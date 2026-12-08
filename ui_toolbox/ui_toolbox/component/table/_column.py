"""table 칸 선언 - 검사, 값 검사, 보일 글자, 정렬 자리.

칸 선언은 dict 하나 - `name`, `type`, `editable`, `open`, `width`(폭 비율 양의 정수, 또는 `content`), `format`(보일 글자 꼴).
yaml 설정이 줌.

- `width: content` 는 내용 맞춤 - 머리글과 보이는 값 중 넓은 쪽. 나머지 폭은 비율 칸이 나눔

- `format` 은 파이썬 format spec(`,` 천 단위, `.1%`, `.4f`) - int, float, str 칸만. 값은 그대로, 보일 글자만
- `color` 칸의 값은 `(r, g, b)` 0 ~ 1 - 칸 배경으로 그리고 글자는 없음. 편집 안 됨
"""

from __future__ import annotations

from typing import Any

__all__ = ["CONTENT", "TYPES", "Blank", "Check_columns", "Check_names", "Check_value", "Order", "Text"]

#: `width` 의 내용 맞춤 값.
CONTENT = "content"

#: `type` 이름 -> 값의 파이썬 타입.
TYPES: dict[str, type] = {"bool": bool, "int": int, "float": float, "str": str, "color": tuple}

#: 빠지면 실패하는 키.
_REQUIRED = ("name", "type")

#: 빠지면 그 값으로 채우는 키.
_OPTIONAL: dict[str, Any] = {"editable": False, "open": None, "width": None, "format": None}

#: `format` 을 받는 칸 `type`.
_FORMATTED = ("int", "float", "str")


def Check_names(titles: list[str], names) -> None:
    """`names` 가 모두 칸 이름인가.

    Args:
        titles: 칸 이름, 표 차례.
        names: 볼 칸 이름들.

    Raises:
        KeyError: 없는 칸 이름일 때.
    """
    _lost = sorted(set(names) - set(titles))
    if _lost:
        raise KeyError(f"unknown columns {_lost} - have {titles}")


def Check_columns(columns: list[dict]) -> list[dict]:
    """칸 선언을 검사하고 빠진 선택 키를 채운 사본.

    Args:
        columns: 칸 선언. 차례가 곧 보이는 차례.

    Raises:
        ValueError: 키가 빠지거나 모를 때, `name` 이 겹칠 때, `type` 을 모를 때, `format` 이 그 `type` 에 안 맞을 때,
            `color` 칸이 `editable` 일 때.
        TypeError: `editable` 이 bool 이 아닐 때, `open` 이 글자가 아닐 때, `width` 가 양의 정수, `content` 가 아닐 때,
            `format` 이 글자가 아닐 때.
    """
    _out: list[dict] = []
    _seen: set[str] = set()
    for _at, _col in enumerate(columns):
        _missing = [_k for _k in _REQUIRED if _k not in _col]
        if _missing:
            raise ValueError(f"column {_at}: missing keys {_missing}")
        _unknown = set(_col) - set(_REQUIRED) - set(_OPTIONAL)
        if _unknown:
            raise ValueError(f"column {_col['name']!r}: unknown keys {sorted(_unknown)}")
        if _col["name"] in _seen:
            raise ValueError(f"duplicate column name {_col['name']!r}")
        if _col["type"] not in TYPES:
            raise ValueError(f"column {_col['name']!r}: unknown type {_col['type']!r} - "
                             f"known {list(TYPES)}")
        _full = {**_OPTIONAL, **_col}
        if not isinstance(_full["editable"], bool):
            raise TypeError(f"column {_col['name']!r}: editable must be bool - got {_full['editable']!r}")
        if _full["open"] is not None and not isinstance(_full["open"], str):
            raise TypeError(f"column {_col['name']!r}: open must be a region name - got {_full['open']!r}")
        _w = _full["width"]
        if _w is not None and _w != CONTENT and (type(_w) is not int or _w <= 0):
            raise TypeError(f"column {_col['name']!r}: width must be a positive int or {CONTENT!r} - got {_w!r}")
        _Check_format(_full)
        if _full["type"] == "color" and _full["editable"]:
            raise ValueError(f"column {_col['name']!r}: color is not editable")
        _seen.add(_col["name"])
        _out.append(_full)
    return _out


def _Check_format(column: dict) -> None:
    """`format` 이 글자이고 그 칸 `type` 의 빈 값에 쓸 수 있나. 없으면 지나감.

    Raises:
        TypeError: 글자가 아닐 때.
        ValueError: `format` 을 안 받는 `type` 일 때, 그 `type` 에 안 맞는 spec 일 때.
    """
    _spec = column["format"]
    if _spec is None:
        return
    if not isinstance(_spec, str):
        raise TypeError(f"column {column['name']!r}: format must be text - got {_spec!r}")
    if column["type"] not in _FORMATTED:
        raise ValueError(f"column {column['name']!r}: format only for {list(_FORMATTED)} - got {column['type']}")
    try:
        format(Blank(column), _spec)
    except ValueError as _e:
        raise ValueError(f"column {column['name']!r}: format {_spec!r} does not fit {column['type']} - {_e}") from _e


def Check_value(column: dict, value: Any) -> None:
    """값이 칸 `type` 과 맞나. None 은 빈칸이라 늘 맞음.

    타입은 정확히 같아야 함 - bool 은 int 칸에 안 들어감. 예외는 float 칸의 int - yaml, JSON 이 `1.0` 을 `1` 로 적음.
    `color` 는 0 ~ 1 수 셋의 tuple.

    Raises:
        TypeError: 어긋날 때.
        ValueError: `color` 의 수가 셋이 아니거나 0 ~ 1 밖일 때.
    """
    if value is None:
        return
    if column["type"] == "color":
        _Check_color(column, value)
        return
    _want = TYPES[column["type"]]
    if type(value) is not _want and not (_want is float and type(value) is int):
        raise TypeError(f"column {column['name']!r} is {column['type']} - "
                        f"got {value!r} ({type(value).__name__})")


def _Check_color(column: dict, value: Any) -> None:
    """`(r, g, b)` - tuple, 수 셋(bool 아님), 0 ~ 1.

    Raises:
        TypeError: tuple 이 아니거나 수가 아닐 때.
        ValueError: 셋이 아니거나 0 ~ 1 밖일 때.
    """
    if type(value) is not tuple or any(type(_c) not in (int, float) for _c in value):
        raise TypeError(f"column {column['name']!r} is color - got {value!r}")
    if len(value) != 3 or any(not 0 <= _c <= 1 for _c in value):
        raise ValueError(f"column {column['name']!r} is color (r, g, b) in 0 .. 1 - got {value!r}")


def Text(column: dict, value: Any) -> str:
    """값 -> 보일 글자. None, `color` 는 빈 글자. `format` 이 있으면 그 꼴로."""
    if value is None or column["type"] == "color":
        return ""
    return str(value) if column["format"] is None else format(value, column["format"])


def Blank(column: dict) -> Any:
    """그 칸 타입의 빈 값 - `False`, `0`, `0.0`, `""`, `()`."""
    return TYPES[column["type"]]()


def Order(column: dict, value: Any) -> tuple[bool, Any]:
    """값 -> 정렬 열쇠. None 은 뒤로 - 그 칸 타입의 빈 값으로 바꿔 넣음(None 끼리 비교하면 에러).

    한 칸에는 타입 하나 - `Check_value` 가 막음.
    """
    if value is None:
        return (True, Blank(column))
    return (False, value)
