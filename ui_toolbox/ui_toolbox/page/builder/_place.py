"""놓기 - `place` 검사, 부모 adapter 로 넣기, 메뉴 막대 자리, 접기.

- 접기는 builder 의 일 - `place` 에서 `fold`, `folded` 를 먼저 읽고 나머지만 adapter 로. adapter 는 접기를 모름
- 접기를 받는 부모 - 세로 배치(`Box_adapter`), 세로 나눔 막대(`Splitter_adapter`). 자식은 `Section`
- 접기 버튼은 머리 줄 맨 앞. 세로 배치는 Qt 배치가 자리를 줄임, 나눔 막대는 크기를 다시 나눔 - 접으면 그 구역을 머리 줄 높이로
  못박고 남는 몫을 다음 형제(없으면 앞)에게, 펴면 이전 크기로. 이전 크기가 없으면(처음부터 접힘) 원하는 크기만큼 가장 큰 형제에게서
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenuBar, QSplitter, QToolButton, QWidget

from ...component.layout._adapter import Adapter
from ...component.layout._section import Section
from ._make import At
from ._qt import Box_adapter, Splitter_adapter

__all__ = ["FOLD_PLACE", "Bar", "Put"]

#: Qt 의 `QWIDGETSIZE_MAX` - `제한 없음` 파수값. PySide6 빌드에 따라 심볼이 없어 값으로 둠.
_MAX_H = 16_777_215

#: 접기를 읽는 `place` 키.
FOLD_PLACE = frozenset({"fold", "folded"})


def _fold_of(holder: QWidget, adapter: type[Adapter], child: QWidget, place: dict) -> bool | None:
    """`place` 의 접기 - 접기 버튼을 붙일 때 처음 접힘 여부, 안 붙일 때 None.

    Raises:
        TypeError: `fold`, `folded` 가 참거짓이 아닐 때, `Section` 이 아닌 자식.
        ValueError: `fold` 없는 `folded`, 세로 배치도 세로 나눔 막대도 아닌 부모.
    """
    _fold, _folded = place.get("fold", False), place.get("folded", False)
    if not isinstance(_fold, bool) or not isinstance(_folded, bool):
        raise TypeError(f"fold, folded must be true or false - got {_fold!r}, {_folded!r}")
    if _folded and not _fold:
        raise ValueError("folded needs fold: true - no button to open it")
    if not _fold:
        return None
    if not isinstance(child, Section):
        raise TypeError(f"fold needs a Section child - got {type(child).__name__}")
    if not (issubclass(adapter, (Box_adapter, Splitter_adapter)) and adapter.Vertical(holder)):
        raise ValueError("fold needs a vertical box or splitter parent")
    return _folded


def _fold_button(section: Section, folded: bool) -> None:
    """머리 줄 맨 앞에 접기 버튼 - 누름이 `Section.set_folded` 로, 화살표는 `folded` 를 따름."""
    _button = QToolButton()
    _button.setCheckable(True)
    _button.setAutoRaise(True)

    def _arrow(now: bool) -> None:
        _button.setArrowType(Qt.ArrowType.RightArrow if now else Qt.ArrowType.DownArrow)
        _button.setChecked(now)

    section.lead(_button)
    section.folded.connect(_arrow)
    _button.toggled.connect(section.set_folded)
    _arrow(folded)
    section.set_folded(folded)


def _fit(splitter: QSplitter, section: Section, folded: bool, last: dict[str, int]) -> None:
    """나눔 막대에서 접힘에 맞춰 크기를 다시 나눔. `last` 는 접기 전 크기 - 펼 때 되돌림."""
    _at = splitter.indexOf(section)
    _sizes = splitter.sizes()
    _others = [_i for _i in range(len(_sizes)) if _i != _at]
    if folded:
        _head = section.head_height()
        last["size"] = _sizes[_at]
        section.setMaximumHeight(_head)
        if _others:
            _to = next((_i for _i in _others if _i > _at), _others[-1])
            _sizes[_to] += max(_sizes[_at] - _head, 0)
        _sizes[_at] = _head
    else:
        section.setMaximumHeight(_MAX_H)
        _want = last.pop("size", section.sizeHint().height())
        if _others:
            _from = max(_others, key=lambda _i: _sizes[_i])
            _take = min(max(_want - _sizes[_at], 0), _sizes[_from])
            _sizes[_from] -= _take
            _sizes[_at] += _take
    splitter.setSizes(_sizes)


def _fold(holder: QWidget, section: Section, folded: bool) -> None:
    """넣은 `Section` 에 접기를 붙임 - 버튼, 나눔 막대면 크기 다시 나누기."""
    _fold_button(section, folded)
    if not isinstance(holder, QSplitter):
        return
    if folded:   # 처음 접힘 - 아직 크기가 없어 나누지 않고 높이만 못박음
        section.setMaximumHeight(section.head_height())
    _last: dict[str, int] = {}
    section.folded.connect(lambda _now: _fit(holder, section, _now, _last))   # 버튼 뒤 - 처음 접힘이 크기 계산을 안 부르게


def Put(holder: QWidget, adapter: type[Adapter], child: QWidget, title: str, place: dict, where: str) -> None:
    """자식 하나를 `holder` 에 그 adapter 로 놓음. 접기(`fold`, `folded`)는 여기서, 나머지 `place` 는 adapter 로.

    Raises:
        ValueError: adapter 도 접기도 안 받는 `place` 키, `place` 의 값이 어긋날 때.
        TypeError: `place` 의 값의 자료형이 어긋날 때.
    """
    _rest = {_k: _v for _k, _v in place.items() if _k not in FOLD_PLACE}
    _unknown = sorted(set(_rest) - adapter.PLACE)
    if _unknown:
        raise ValueError(f"{where}.place: unknown keys {_unknown} - known {sorted(adapter.PLACE | FOLD_PLACE)}")
    with At(f"{where}.place"):
        _folded = _fold_of(holder, adapter, child, place)
        adapter.Add(holder, child, title, _rest)
        if _folded is not None:
            _fold(holder, child, _folded)


def Bar(holder: QWidget, adapter: type[Adapter], where: str) -> QMenuBar:
    """`holder` 의 메뉴 막대 - 그 adapter 로.

    Raises:
        TypeError: 메뉴 막대를 걸 자리가 없을 때.
    """
    with At(f"{where}.action.menu"):
        return adapter.Menu_bar(holder)
