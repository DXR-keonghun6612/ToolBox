"""짓기 - 이름 -> 클래스, 클래스 -> adapter, 부모를 주며 생성, root 와 popup 본문에 걸기, link 의 창.

- 이름(`object_type`) - `qt_` 로 시작하면 PySide6 `QtWidgets`, page 틀(`Main`, `Popup`, `Progress_popup`)은 여기서, 나머지는
  `component` 등록표
- 없는 이름은 실패, 기본으로 안 물러남
- adapter - 클래스 속성 `ADAPTER` 가 먼저, 다음은 Qt 표(`_qt`). 없으면 잎 - 자식을 안 받음
- `parent` 는 builder 가 넣음 - config `args` 에 적으면 실패
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from PySide6 import QtWidgets
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QDialog, QMenu, QVBoxLayout, QWidget

from .. import component
from ..component.layout._adapter import Adapter
from ..page._main import Main
from ..page._popup import Popup
from ..page._progress import Progress_popup
from ._node import Action
from ._qt import TABLE, Layout_adapter

__all__ = [
    "PAGE", "QT", "Adapter_of", "At", "Find", "Find_at", "Install", "Is_class", "Make", "Make_menu", "Make_window",
]

#: 이 접두가 붙으면 PySide6 에서 찾음.
QT = "qt_"

#: page 틀 - 등록표 없이 여기서 앎.
PAGE: dict[str, type] = {"Main": Main, "Popup": Popup, "Progress_popup": Progress_popup}


@contextmanager
def At(where: str, build: bool = False) -> Iterator[None]:
    """안에서 난 실패에 자리를 붙여 같은 꼴로 다시 냄.

    Args:
        where: 붙일 자리.
        build: 생성자 호출인가 - PySide6 는 모르는 키워드를 `AttributeError` 로 내서 `TypeError` 로 바꿈.
    """
    try:
        yield
    except KeyError as _e:
        raise KeyError(f"{where}: {_e.args[0]}") from _e
    except ValueError as _e:
        raise ValueError(f"{where}: {_e}") from _e
    except TypeError as _e:
        raise TypeError(f"{where}: {_e}") from _e
    except AttributeError as _e:
        if not build:
            raise
        raise TypeError(f"{where}: {_e}") from _e


# ── 찾기 ─────────────────────────────────────────────────────────────────────
def Find(name: str) -> type:
    """이름의 클래스.

    Raises:
        TypeError: 이름이 글자가 아닐 때.
        KeyError: 없는 이름일 때, page 의 것과 component 이름이 겹칠 때.
    """
    if not isinstance(name, str):
        raise TypeError(f"class must be str - got {name!r}")
    if name.startswith(QT):
        _cls = getattr(QtWidgets, name[len(QT):], None)
        if not isinstance(_cls, type):
            raise KeyError(f"not in PySide6 QtWidgets: {name!r}")
        return _cls
    if name in PAGE:
        if _registered(name):
            raise KeyError(f"name used by both page and component: {name!r}")
        return PAGE[name]
    return component.REGISTRY.Get(name)


def Find_at(name: str, where: str) -> type:
    """`Find` - 실패 글자에 node 자리를 붙임.

    Raises:
        TypeError, KeyError: `Find` 와 같음.
    """
    with At(where):
        return Find(name)


def _registered(name: str) -> bool:
    """component 등록표에 있나 - `Registry` 는 `Get` 만 있어 실패로 판정."""
    try:
        component.REGISTRY.Get(name)
    except KeyError:
        return False
    return True


def Is_class(name: str) -> bool:
    """클래스 이름인가 - Qt 위젯, page 의 것, component."""
    return isinstance(getattr(QtWidgets, name, None), type) or name in PAGE or _registered(name)


def Adapter_of(cls: type) -> type[Adapter] | None:
    """클래스의 adapter. 클래스 속성 `ADAPTER` 가 먼저, 다음은 Qt 표. 없으면 None - 잎."""
    _own = getattr(cls, "ADAPTER", None)
    if _own is not None:
        return _own
    return next((TABLE[_base] for _base in cls.__mro__ if _base in TABLE), None)


# ── 짓기 ─────────────────────────────────────────────────────────────────────
def _split(adapter: type[Adapter] | None, args: dict, where: str) -> tuple[dict, dict]:
    """`args` -> (생성자 인자, 단순 인자). 단순 인자는 `ARGS` 기본값 위에 config 의 것.

    Raises:
        ValueError: `args` 에 `parent` 를 적었을 때.
    """
    if "parent" in args:
        raise ValueError(f"{where}.args: parent is set by the builder - remove it")
    _names = adapter.ARGS if adapter is not None else {}
    _rest = {_k: _v for _k, _v in args.items() if _k not in _names}
    _own = {**_names, **{_k: _v for _k, _v in args.items() if _k in _names}}
    return _rest, _own


def Make(cls: type, args: dict, where: str, parent: QWidget | None) -> QWidget:
    """배치에 드는 것 하나를 지음 - adapter 가 있으면 그것으로, 없으면 잎.

    Raises:
        ValueError: `args` 에 `parent` 를 적었을 때, 단순 인자의 값이 어긋날 때.
        TypeError: 위젯도 Qt 배치도 아닐 때, 생성자가 인자를 안 받을 때. PySide6 는 모르는 키워드를 `AttributeError` 로 냄
    """
    _adapter = Adapter_of(cls)
    if _adapter is None and not issubclass(cls, QWidget):
        raise TypeError(f"{where}: items class must be a widget or layout - got {cls.__name__}")
    _rest, _own = _split(_adapter, args, where)
    with At(f"{where}: cannot build {cls.__name__}({args})", build=True):
        if _adapter is None:
            return cls(**_rest) if parent is None else cls(**_rest, parent=parent)
        return _adapter.Make(cls, _rest, _own, parent)


def Install(target: QWidget, cls: type, args: dict, where: str) -> tuple[QWidget, type[Adapter]]:
    """이미 있는 위젯(root, popup 본문)에 자식을 받는 것을 걺.

    Qt 배치는 `target` 에 바로, 그 밖은 `target` 안에 여백 없는 세로 배치 하나를 두고 거기에.

    Returns:
        (자식을 받을 위젯, 그 adapter).

    Raises:
        TypeError: 자식을 안 받는 클래스일 때, 생성자가 인자를 안 받을 때.
        ValueError: `Make` 와 같음.
    """
    _adapter = Adapter_of(cls)
    if _adapter is None:
        raise TypeError(f"{where}: class must hold children - got {cls.__name__}")
    if issubclass(_adapter, Layout_adapter):
        _rest, _own = _split(_adapter, args, where)
        with At(f"{where}: cannot build {cls.__name__}({args})", build=True):
            return _adapter.Install(target, cls, _rest, _own), _adapter
    _lay = QVBoxLayout(target)
    _lay.setContentsMargins(0, 0, 0, 0)
    _host = Make(cls, args, where, target)
    _lay.addWidget(_host)
    return _host, _adapter


def Make_window(
    cls: type, args: dict, layout: str, where: str,
) -> tuple[QDialog, QWidget | None, type[Adapter] | None]:
    """link 의 창 - 틀(`QDialog` 하위)을 `args` 로 짓고, `layout` 이 있으면 그 본문(`body`)에 배치를 걺.

    Returns:
        (창, 자식을 받을 위젯, 그 adapter). `layout` 이 비면 뒤의 둘은 None.

    Raises:
        TypeError: 틀이 `QDialog` 하위가 아닐 때, `layout` 을 받을 본문이 없을 때, 생성자가 인자를 안 받을 때.
        ValueError: `Make` 와 같음.
        KeyError: `layout` 이 없는 이름일 때.
    """
    if not issubclass(cls, QDialog):
        raise TypeError(
            f"{where}: a link is a window - object_type must be a QDialog class, got {cls.__name__}")
    _pop = Make(cls, args, where, None)
    if not layout:
        return _pop, None, None
    _body = getattr(_pop, "body", None)
    if not isinstance(_body, QWidget):
        raise TypeError(f"{where}.layout: {cls.__name__} has no body to hold a layout")
    return (_pop, *Install(_body, Find_at(layout, f"{where}.layout"), {}, f"{where}.layout"))


def Make_menu(owner: QWidget, host: QWidget, tree: dict[str, Action], where: str) -> None:
    """메뉴 하나를 채움 - `items` 가 있으면 하위 메뉴, 없으면 action. action 은 `owner.action` 묶음에.

    Raises:
        TypeError: `QAction` 이 인자를 안 받을 때.
        KeyError: 같은 key 의 action 이 그 node 에 이미 있을 때 - 자리, 하위 메뉴와 상관없이 하나.
    """
    for _k, _sub in tree.items():
        _where = f"{where}.{_k}"
        _title = _sub.title if _sub.title is not None else _k
        if _sub.items:
            _menu = QMenu(_title, owner)
            _menu.setObjectName(_k)
            host.addAction(_menu.menuAction())
            Make_menu(owner, _menu, _sub.items, f"{_where}.items")
            continue
        with At(f"{_where}: cannot build QAction({_sub.args})", build=True):
            _act = QAction(_title, owner, **_sub.args)
        owner.action.put(_k, _act, f"{_where} (one per node across places and submenus)")
        _act.setObjectName(_k)
        host.addAction(_act)
