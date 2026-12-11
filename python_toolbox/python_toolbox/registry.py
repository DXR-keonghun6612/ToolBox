"""이름 -> 클래스, Callable 등록표 `Registry`. 다른 모듈을 모름.

잘못된 상속, Callable 인자 수 불일치, 이름 겹침을 등록 시점에 막음. 등록 이름은 늘 받음 - 기본값 없음.
"""
from __future__ import annotations

import collections.abc
import inspect
from collections.abc import Callable
from typing import Any, Generic, TypeVar, cast, get_args, get_origin, overload

T = TypeVar("T")
C = TypeVar("C")
C_Type = TypeVar("C_Type")

#: 인자 수로 세는 인자의 종류 - 위치로 받는 것.
_POSITIONAL = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.POSITIONAL_ONLY)


class Registry(Generic[T]):
    """이름 -> 클래스(`target_type` 의 하위) 또는 Callable(`target_type` 의 꼴) 등록표.

    Attributes:
        name: 오류 메시지에 쓰는 등록표 이름.
        target_type: 등록할 클래스의 부모, 또는 `Callable[[...], ...]` 꼴.
    """

    def __init__(self, name: str, target_type: Any) -> None:
        """Raises:
            TypeError: `target_type` 이 클래스도 `Callable` 꼴도 아님.
        """
        self.name = name
        self.target_type = target_type
        self._module_dict: dict[str, T] = {}
        self._is_callable_target = get_origin(target_type) is collections.abc.Callable
        #: 받을 위치 인자 수. -1 이면 세지 않음(`Callable[..., R]`).
        self._param_count = -1
        if self._is_callable_target:
            _args = get_args(target_type)
            if _args and _args[0] is not ...:
                self._param_count = len(_args[0])
        elif not isinstance(target_type, type):
            raise TypeError(f"{name}: unsupported target_type {target_type}")

    @overload
    def Get(self, key: str) -> T: ...
    @overload
    def Get(self, key: str, expected: type[C_Type]) -> type[C_Type]: ...

    def Get(self, key: str, expected: type | None = None) -> Any:
        """등록된 것.

        Args:
            key: 등록 이름.
            expected: 주면 그 하위 클래스여야 함.

        Raises:
            KeyError: 없는 이름.
            TypeError: `expected` 의 하위 클래스가 아님.
        """
        if key not in self._module_dict:
            raise KeyError(f"{self.name}: '{key}' is not registered")
        _found = self._module_dict[key]
        if expected is None:
            return _found
        if inspect.isclass(_found) and issubclass(_found, expected):
            return cast(type, _found)
        raise TypeError(f"{self.name}: '{key}' is not a subclass of {expected.__name__}")

    def Register(self, name: str) -> Callable[[C], C]:
        """그 이름으로 등록하는 decorator - 등록한 것을 그대로 돌려줌.

        Args:
            name: 등록 이름.

        Raises:
            TypeError: 등록표의 종류(클래스 / Callable)와 다름, `target_type` 의 하위 아님, 인자 수가 다름.
            ValueError: 이름이 빔.
            KeyError: 이미 있는 이름.
        """
        def _register(obj: C) -> C:
            self._Check(obj)
            if not name:
                raise ValueError(f"{self.name}: registration name is empty")
            if name in self._module_dict:
                raise KeyError(f"{self.name}: '{name}' is already registered")
            self._module_dict[name] = cast(T, obj)
            return obj

        return _register

    def _Check(self, obj: Any) -> None:
        """등록할 것이 이 등록표에 맞는지.

        Raises:
            TypeError: 종류가 다름, 하위 클래스 아님, 인자 수가 다름.
        """
        _label = getattr(obj, "__name__", repr(obj))
        if inspect.isclass(obj) == self._is_callable_target:
            _kind = "callables" if self._is_callable_target else "classes"
            raise TypeError(f"{self.name}: '{_label}' does not fit, this registry takes {_kind}")
        if inspect.isclass(obj):
            if not issubclass(obj, self.target_type):
                raise TypeError(f"{self.name}: '{_label}' is not a subclass of {self.target_type.__name__}")
            return
        if not callable(obj):
            raise TypeError(f"{self.name}: '{_label}' is not callable")
        if self._param_count < 0:
            return
        _params = [_p for _p in inspect.signature(obj).parameters.values() if _p.kind in _POSITIONAL]
        if len(_params) != self._param_count:
            raise TypeError(
                f"{self.name}: '{_label}' takes {len(_params)} positional args, expected {self._param_count}")
