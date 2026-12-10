"""타입이 있는 값의 형식과 값 `Data_Schema` - 칸 선언, dict <-> 객체, 타입 검사, 정체성. 다른 모듈을 모름.

중첩 dict 는 두 꼴 - 저장용(`Serialize`), 정체성(`Identity`). 칸 값의 `Data_Schema` 는 그 메서드로 재귀, container 는 list 로.
규칙 상자는 클래스 속성 - 파생에서 MRO 로 합쳐짐.
JSON 기본 값 밖의 값(배열 등)은 그 값을 감싼 하위 클래스가 맡음 - `Digest`, `Save`, `Load` 를 override. `Path` 는 글로 잼.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, fields, replace
from functools import cache
from pathlib import Path
from types import UnionType
from typing import Any, ClassVar, TypeVar, Union, get_args, get_origin, get_type_hints

S_Type = TypeVar("S_Type", bound="Data_Schema")

#: 단순 타입 검사 - 칸 타입 -> 받는 값 타입.
_ACCEPT: dict[type, tuple[type, ...]] = {
    int: (int,), float: (int, float), str: (str,), bool: (bool,)}
#: 파생에서 부모 것과 합치는 규칙 상자.
_RULE_BOXES = (
    "__exclude_serialize__", "__exclude_extract__", "__exclude_identity__",
    "__unpack_extract__", "__custom_keys__"
)


@dataclass
class Data_Schema:
    """칸 선언이 있는 값의 부모 - 칸 타입 읽기, dict <-> 객체, 타입 검사, 정체성."""

    #: 값을 따로 쓰는 파일의 확장자 - `Save` 를 override 한 타입.
    SUFFIX: ClassVar[str] = ""

    __exclude_serialize__: ClassVar[set[str]] = set()  #: `Serialize` 에서 빼는 칸.
    __exclude_extract__: ClassVar[set[str]] = set()    #: `Extract` 에서 빼는 칸.
    __exclude_identity__: ClassVar[set[str]] = set()   #: 정체성(`Hash`, `Field_hashes`, `Diff`)에서 빼는 칸.
    __unpack_extract__: ClassVar[set[str]] = set()     #: `Extract` 에서 풀어 넣는 dict 칸.
    __custom_keys__: ClassVar[dict[str, str]] = {}     #: 칸 이름 -> 저장용 key. `From_dict` 는 거꾸로 읽음.

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        for _name in _RULE_BOXES:
            _merged = type(getattr(Data_Schema, _name))()
            for _base in reversed(cls.__mro__):
                _merged.update(getattr(_base, _name, ()))
            setattr(cls, _name, _merged)

    @classmethod
    @cache
    def Fields(cls) -> dict[str, tuple[Any, bool]]:
        """칸 -> `(실제 타입, None 허용)`. `X | None` 은 `X` 로 벗김, 갈래가 둘 이상이면 annotation 그대로. `Any` 는 None 허용."""
        _hints = get_type_hints(cls)
        _out: dict[str, tuple[Any, bool]] = {}
        for _f in fields(cls):
            _hint = _hints[_f.name]
            if get_origin(_hint) in (Union, UnionType):
                _args = [_a for _a in get_args(_hint) if _a is not type(None)]
                _out[_f.name] = (_args[0] if len(_args) == 1 else _hint, len(_args) < len(get_args(_hint)))
            else:
                _out[_f.name] = (_hint, _hint is Any)
        return _out

    def Check(self) -> None:
        """칸 값의 타입 검사 - `None` 허용, 단순 타입. `float` 칸은 `int` 도, `int` 칸은 `bool` 도 받음.

        Raises:
            TypeError: `None` 을 안 받는 칸에 `None`, 단순 타입 칸의 값 타입이 다름.
        """
        for _name, (_type, _optional) in self.Fields().items():
            _value = getattr(self, _name)
            if _value is None and not _optional:
                raise TypeError(f"{_name}: got None, field is not optional")
            if _value is not None and _type in _ACCEPT and not isinstance(_value, _ACCEPT[_type]):
                raise TypeError(f"{_name}: expected {_type.__name__}, got {type(_value).__name__}")

    @classmethod
    def From_dict(cls: type[S_Type], data: Any, at: str = "") -> S_Type:
        """`Serialize` 의 거꾸로 - 칸 타입(`X`, `list[X]`, `dict[str, X]`)을 따라 안쪽 `Data_Schema` 까지.

        Args:
            data: 지을 노드.
            at: 오류 메시지의 경로.

        Raises:
            TypeError: dict 아님, 모르는 칸, 칸 값 타입이 다름.
        """
        if not isinstance(data, dict):
            raise TypeError(f"{at or '<root>'}: expected a mapping for {cls.__name__}, got {type(data).__name__}")
        try:
            return cls(**cls._Values(data, at))
        except TypeError as _e:
            raise TypeError(f"{at or '<root>'}: {_e}") from _e

    def Replace(self: S_Type, data: dict[str, Any]) -> S_Type:
        """받은 칸만 바꾼 새 객체 - 값은 `From_dict` 처럼 지음.

        Raises:
            TypeError: 모르는 칸, 칸 값 타입이 다름.
        """
        try:
            return replace(self, **type(self)._Values(data, ""))
        except TypeError as _e:
            raise TypeError(f"<root>: {_e}") from _e

    @classmethod
    def _Values(cls, data: dict[str, Any], at: str) -> dict[str, Any]:
        """저장용 key -> 값 을 칸 이름 -> 지은 값 으로 - `Data_Schema` 칸은 그 클래스의 `From_dict`."""
        def _Build(hint: Any, value: Any, where: str) -> Any:
            if value is None:
                return None
            if isinstance(hint, type) and issubclass(hint, Data_Schema):
                return hint.From_dict(value, where)
            _item = get_args(hint)[-1] if get_args(hint) else None
            if get_origin(hint) is list and isinstance(value, list):
                return [_Build(_item, _v, f"{where}[{_i}]") for _i, _v in enumerate(value)]
            if get_origin(hint) is dict and isinstance(value, dict):
                return {_k: _Build(_item, _v, f"{where}.{_k}") for _k, _v in value.items()}
            return value

        _names = {_k: _n for _n, _k in cls.__custom_keys__.items()}
        _fields = cls.Fields()
        _out: dict[str, Any] = {}
        for _k, _v in data.items():
            _n = _names.get(_k, _k)
            _out[_n] = _Build(_fields[_n][0] if _n in _fields else None, _v, f"{at}.{_k}" if at else str(_k))
        return _out

    def Serialize(self, names: Iterable[str] | None = None) -> dict[str, Any]:
        """저장용 중첩 dict - `__exclude_serialize__` 칸은 빼고 key 는 `__custom_keys__`. `names` 를 주면 그 칸만.

        Raises:
            KeyError: 없는 칸 이름.
        """
        _out = self._Walk(identity=False)
        if names is None:
            return _out
        _keys = type(self).__custom_keys__
        _unknown = set(names) - {_f.name for _f in fields(self)}
        if _unknown:
            raise KeyError(f"{type(self).__name__}: no field {sorted(_unknown)}")
        return {_k: _v for _k, _v in _out.items() if _k in {_keys.get(_n, _n) for _n in names}}

    def Extract(self) -> dict[str, Any]:
        """호출용 평탄 dict - 안쪽 `Data_Schema` 칸, `__unpack_extract__` dict 칸은 풀어 넣음. 바꿀 칸은 override."""
        _cls = type(self)
        _out: dict[str, Any] = {}
        for _f in fields(self):
            _value = getattr(self, _f.name)
            if _f.name in _cls.__exclude_extract__:
                continue
            if isinstance(_value, Data_Schema):
                _out.update(_value.Extract())
            elif _f.name in _cls.__unpack_extract__ and isinstance(_value, dict):
                _out.update(_value)
            else:
                _out[_f.name] = _value
        return _out

    def Digest(self) -> str | None:
        """정체성에 들어가는 글 - 내용이 같으면 같은 글. None 이면 칸을 따라 잼. 칸으로 잴 수 없는 값을 감싼 타입이 override."""
        return None

    def Save(self, path: Path) -> None:
        """값을 `path` 에 씀 - 큰 값을 문서 밖 파일로 빼는 타입이 override."""
        raise NotImplementedError(f"{type(self).__name__}: Save not implemented")

    @classmethod
    def Load(cls: type[S_Type], path: Path) -> S_Type:
        """`Save` 가 쓴 파일을 값으로 - `Save` 와 같이 override."""
        raise NotImplementedError(f"{cls.__name__}: Load not implemented")

    def Identity(self) -> Any:
        """정체성 - 칸 이름 그대로, `__exclude_identity__` 칸을 뺀 중첩 dict. `Digest` 가 글을 주면 그 글. `Diff` 에 넘길 남은 꼴."""
        _digest = self.Digest()
        return _digest if _digest is not None else self._Walk(identity=True)

    def Hash(self) -> str:
        """정체성(`Identity`)의 sha256 hex.

        Raises:
            TypeError: JSON 기본 값, `Path`, `Data_Schema` 밖의 값.
        """
        return _Measure(self.Identity())

    def Field_hashes(self) -> dict[str, str]:
        """칸 -> 그 칸 정체성의 sha256 hex. `__exclude_identity__` 칸은 뺌.

        Raises:
            TypeError: `Hash` 와 같음.
        """
        return {_k: _Measure(_v) for _k, _v in self._Walk(identity=True).items()}

    def Diff(self, saved: dict[str, Any], path: str = "") -> list[str]:
        """남은 정체성(`Identity` 를 다시 읽은 dict)과 다른 칸 경로 목록 - 칸 hash 로 비교, `Data_Schema` 칸은 그 `Diff` 로.

        남은 값에 있는 칸만 봄 - 나중에 더한 칸은 안 봄. 남은 값에 있는데 지금 없는 칸은 다름.

        Raises:
            TypeError: `Hash` 와 같음.
        """
        _hashes = self.Field_hashes()
        _out: list[str] = []
        for _k in sorted(saved, key=str):
            if _k in type(self).__exclude_identity__ or _Measure(saved[_k]) == _hashes.get(_k):
                continue
            _p = f"{path}.{_k}" if path else str(_k)
            _v = getattr(self, _k) if _k in _hashes else None
            _out += _v.Diff(saved[_k], _p) if isinstance(_v, Data_Schema) and isinstance(saved[_k], dict) else [_p]
        return _out

    def _Walk(self, identity: bool) -> dict[str, Any]:
        """칸마다 걸은 dict - 칸 값의 `Data_Schema` 는 그 `Identity` / `Serialize`, container 는 list(set 은 정렬)."""
        def _Value(value: Any) -> Any:
            if isinstance(value, Data_Schema):
                return value.Identity() if identity else value.Serialize()
            if isinstance(value, dict):
                return {_k: _Value(_v) for _k, _v in value.items()}
            if isinstance(value, set):
                return sorted((_Value(_v) for _v in value), key=repr)
            if isinstance(value, (list, tuple)):
                return [_Value(_v) for _v in value]
            return value

        _cls = type(self)
        _skip = _cls.__exclude_identity__ if identity else _cls.__exclude_serialize__
        _keys = {} if identity else _cls.__custom_keys__
        return {_keys.get(_f.name, _f.name): _Value(getattr(self, _f.name)) for _f in fields(self) if _f.name not in _skip}

def _Measure(value: Any) -> str:
    """걸어 둔 값의 sha256 hex - key 차례, 숫자 표기가 고정된 JSON. `Path` 는 글, 그 밖의 JSON 밖 값은 실패."""
    def _Digest(leaf: Any) -> str:
        if isinstance(leaf, Path):
            return str(leaf)
        raise TypeError(f"{type(leaf).__name__}: cannot measure identity - wrap it in a Data_Schema with Digest")

    _text = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=_Digest)
    return hashlib.sha256(_text.encode("utf-8")).hexdigest()
