"""`Data_Schema` 의 바탕 - field 선언과 타입 검사, dict <-> 객체. 다른 모듈을 모름.

규칙 상자는 클래스 속성 - 파생에서 MRO 로 합쳐짐.
중첩 dict 로 걷기(`_Walk`)는 field 값의 schema 를 받은 함수로 - 저장용은 `Serialize`, 정체성은 `_identity`.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, fields, replace
from functools import cache
from types import UnionType
from typing import (
    Any, ClassVar, TypeVar, Union, get_args, get_origin, get_type_hints)

S_Type = TypeVar("S_Type", bound="_Typed")

#: 타입 검사 - field 타입(그릇은 `dict[...]`, `list[...]` 의 바깥) -> 받는 값 타입.
_ACCEPT: dict[type, tuple[type, ...]] = {
    int: (int,), float: (int, float), str: (str,), bool: (bool,), dict: (dict,), list: (list,)}
#: 파생에서 부모 것과 합치는 규칙 상자.
_RULE_BOXES = (
    "__exclude_serialize__", "__exclude_extract__", "__exclude_identity__",
    "__unpack_extract__", "__custom_keys__"
)


@dataclass
class _Typed:
    """field 선언이 있는 값의 바탕 - field 타입 읽기, 타입 검사, dict <-> 객체."""

    __exclude_serialize__: ClassVar[set[str]] = set()  #: `Serialize` 에서 빼는 칸.
    __exclude_extract__: ClassVar[set[str]] = set()    #: `Extract` 에서 빼는 칸.
    __exclude_identity__: ClassVar[set[str]] = set()   #: 정체성(`Hash`, `Field_hashes`, `Diff`)에서 빼는 칸.
    __unpack_extract__: ClassVar[set[str]] = set()     #: `Extract` 에서 풀어 넣는 dict 칸.
    __custom_keys__: ClassVar[dict[str, str]] = {}     #: 칸 이름 -> 저장용 key. `From_dict` 는 거꾸로 읽음.

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        for _name in _RULE_BOXES:
            _merged = type(getattr(_Typed, _name))()
            for _base in reversed(cls.__mro__):
                _merged.update(getattr(_base, _name, ()))
            setattr(cls, _name, _merged)

    @classmethod
    @cache
    def Fields(cls) -> dict[str, tuple[Any, bool]]:
        """field -> `(실제 타입, None 허용)`. `Any` 는 None 허용.

        `X | None` 은 `X` 로 벗김, 갈래가 둘 이상이면 annotation 그대로.
        """
        _hints = get_type_hints(cls)
        _out: dict[str, tuple[Any, bool]] = {}
        for _f in fields(cls):
            _hint = _hints[_f.name]
            if get_origin(_hint) in (Union, UnionType):
                _args = [_a for _a in get_args(_hint) if _a is not type(None)]
                _type = _args[0] if len(_args) == 1 else _hint
                _optional = len(_args) < len(get_args(_hint))
                _out[_f.name] = (_type, _optional)
            else:
                _out[_f.name] = (_hint, _hint is Any)
        return _out

    def Check(self) -> None:
        """field 값의 타입 검사 - `None` 허용, 단순 타입, 그릇(`dict`, `list`). `float` field 는 `int` 도, `int` field 는
        `bool` 도 받음. 그릇 안의 값은 안 봄.

        Raises:
            TypeError: `None` 을 안 받는 field 에 `None`, 단순 타입, 그릇 field 의 값 타입이 다름.
        """
        for _name, (_type, _optional) in self.Fields().items():
            _value = getattr(self, _name)
            if _value is None:
                if not _optional:
                    raise TypeError(f"{_name}: got None, field is not optional")
                continue
            _want = _ACCEPT.get(_type) or _ACCEPT.get(get_origin(_type) or _type)
            if _want is not None and not isinstance(_value, _want):
                raise TypeError(f"{_name}: expected {_want[0].__name__}, got {type(_value).__name__}")

    @classmethod
    def From_dict(cls: type[S_Type], data: Any, at: str = "") -> S_Type:
        """`Serialize` 의 거꾸로 - field 타입(`X`, `list[X]`, `dict[str, X]`)을 따라 안쪽 schema 까지.

        Args:
            data: 지을 노드.
            at: 오류 메시지의 경로.

        Raises:
            TypeError: dict 아님, 모르는 field, field 값 타입이 다름.
        """
        _where = at or "<root>"
        if not isinstance(data, dict):
            raise TypeError(f"{_where}: expected a mapping for {cls.__name__}, got {type(data).__name__}")
        try:
            return cls(**cls._Values(data, at))
        except TypeError as _e:
            raise TypeError(f"{_where}: {_e}") from _e

    def Replace(self: S_Type, data: dict[str, Any]) -> S_Type:
        """받은 field 만 바꾼 새 객체 - 값은 `From_dict` 처럼 지음.

        Raises:
            TypeError: 모르는 field, field 값 타입이 다름.
        """
        try:
            return replace(self, **type(self)._Values(data, ""))
        except TypeError as _e:
            raise TypeError(f"<root>: {_e}") from _e

    @classmethod
    def _Values(cls, data: dict[str, Any], at: str) -> dict[str, Any]:
        """저장용 key -> 값 을 field 이름 -> 지은 값 으로 - schema field 는 그 클래스의 `From_dict`."""
        def _Build(hint: Any, value: Any, where: str) -> Any:
            if value is None:
                return None
            if isinstance(hint, type) and issubclass(hint, _Typed):
                return hint.From_dict(value, where)
            _item = get_args(hint)[-1] if get_args(hint) else None
            if get_origin(hint) is list and isinstance(value, list):
                return [_Build(_item, _v, f"{where}[{_i}]") for _i, _v in enumerate(value)]
            if get_origin(hint) is dict and isinstance(value, dict):
                return {_k: _Build(_item, _v, f"{where}.{_k}") for _k, _v in value.items()}
            return value

        _names = {_k: _n for _n, _k in cls.__custom_keys__.items()}
        _fields = cls.Fields()
        _prefix = f"{at}." if at else ""
        _out: dict[str, Any] = {}
        for _k, _v in data.items():
            _n = _names.get(_k, _k)
            _hint = _fields[_n][0] if _n in _fields else None
            _out[_n] = _Build(_hint, _v, f"{_prefix}{_k}")
        return _out

    def Serialize(self, names: Iterable[str] | None = None) -> dict[str, Any]:
        """저장용 중첩 dict - `__exclude_serialize__` field 는 빼고 key 는 `__custom_keys__`.

        Args:
            names: 내보낼 field 이름. 비면 전부.

        Raises:
            KeyError: 없는 field 이름.
        """
        _cls = type(self)
        _out = self._Walk(_cls.__exclude_serialize__, _cls.__custom_keys__, lambda _v: _v.Serialize())
        if names is None:
            return _out
        _wanted = {_cls.__custom_keys__.get(_n, _n) for _n in self._Names(names)}
        return {_k: _v for _k, _v in _out.items() if _k in _wanted}

    def Extract(self) -> dict[str, Any]:
        """호출용 평탄 dict - 안쪽 schema field, `__unpack_extract__` dict field 는 풀어 넣음.

        바꿀 field 는 override.
        """
        _cls = type(self)
        _out: dict[str, Any] = {}
        for _f in fields(self):
            _value = getattr(self, _f.name)
            if _f.name in _cls.__exclude_extract__:
                continue
            _unpack = _f.name in _cls.__unpack_extract__
            if isinstance(_value, _Typed):
                _out.update(_value.Extract())
            elif _unpack and isinstance(_value, dict):
                _out.update(_value)
            else:
                _out[_f.name] = _value
        return _out

    def _Names(self, names: Iterable[str] | None) -> list[str]:
        """고른 field 이름 - 비면 전부, `__exclude_serialize__` 는 뺌.

        Raises:
            KeyError: 없는 field 이름.
        """
        _all = [_f.name for _f in fields(self)]
        _wanted = _all if names is None else list(names)
        _unknown = set(_wanted) - set(_all)
        if _unknown:
            raise KeyError(f"{type(self).__name__}: no field {sorted(_unknown)}")
        _skip = type(self).__exclude_serialize__
        return [_n for _n in _wanted if _n not in _skip]

    def _Walk(
        self, skip: set[str], keys: dict[str, str], nested: Callable[[_Typed], Any]
    ) -> dict[str, Any]:
        """field 마다 걸은 dict - `skip` field 는 빼고 key 는 `keys`.

        field 값의 schema 는 `nested`, container 는 list(set 은 정렬).
        """
        def _Value(value: Any) -> Any:
            if isinstance(value, _Typed):
                return nested(value)
            if isinstance(value, dict):
                return {_k: _Value(_v) for _k, _v in value.items()}
            if isinstance(value, set):
                return sorted((_Value(_v) for _v in value), key=repr)
            if isinstance(value, (list, tuple)):
                return [_Value(_v) for _v in value]
            return value

        return {
            keys.get(_f.name, _f.name): _Value(getattr(self, _f.name))
            for _f in fields(self) if _f.name not in skip
        }
