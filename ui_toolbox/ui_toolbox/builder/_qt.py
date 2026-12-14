"""Qt 상자의 adapter 와 표, 단순 값 -> Qt 값. 바탕은 `component/layout` 의 `Adapter`.

adapter 가 없는 Qt 위젯의 enum 값(글자 정렬 등)은 config 로 못 줌 - 소비처 코드에서.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QBoxLayout,
    QFormLayout,
    QGridLayout,
    QLayout,
    QMenuBar,
    QSplitter,
    QTabWidget,
    QWidget,
)

from ..component.layout._adapter import Adapter

__all__ = ["Box_Adapter", "Layout_Adapter", "Splitter_Adapter", "TABLE"]

#: 정렬 글자 -> Qt 값.
_ALIGN = {
    "left": Qt.AlignmentFlag.AlignLeft,
    "right": Qt.AlignmentFlag.AlignRight,
    "hcenter": Qt.AlignmentFlag.AlignHCenter,
    "top": Qt.AlignmentFlag.AlignTop,
    "bottom": Qt.AlignmentFlag.AlignBottom,
    "vcenter": Qt.AlignmentFlag.AlignVCenter,
    "center": Qt.AlignmentFlag.AlignCenter,
}

#: 탭 자리 글자 -> Qt 값.
_TABS = {
    "top": QTabWidget.TabPosition.North,
    "bottom": QTabWidget.TabPosition.South,
    "left": QTabWidget.TabPosition.West,
    "right": QTabWidget.TabPosition.East,
}


def _align(text: Any) -> Qt.AlignmentFlag:
    """정렬 글자 -> Qt 값. `_ALIGN` 의 낱말을 공백으로 이음.

    Raises:
        TypeError: 글자가 아닐 때.
        ValueError: 비었거나 모르는 낱말일 때.
    """
    if not isinstance(text, str):
        raise TypeError(f"align must be text - got {text!r}")
    _words = text.split()
    _unknown = [_w for _w in _words if _w not in _ALIGN]
    if not _words or _unknown:
        raise ValueError(f"align {text!r} - known words {list(_ALIGN)}")
    _out = Qt.AlignmentFlag(0)
    for _w in _words:
        _out |= _ALIGN[_w]
    return _out


def _int(value: Any, name: str) -> int:
    """정수인가 - 참거짓은 아님.

    Raises:
        TypeError: 아닐 때.
    """
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer - got {value!r}")
    return value


class Layout_Adapter(Adapter):
    """Qt 배치 - 빈 위젯에 걸어 감쌈, 찾기, 숨기기, style 이 그 위젯에. 자식은 끝에, 놓기 정보 없음."""

    @classmethod
    def Make(cls, widget_cls: type, args: dict, own: dict, parent: QWidget | None) -> QWidget:
        _w = QWidget(parent)
        cls.Install(_w, widget_cls, args, own)
        return _w

    @classmethod
    def Install(cls, target: QWidget, widget_cls: type, args: dict, own: dict) -> QWidget:
        """이미 있는 위젯(root, popup 본문)에 배치를 걺. 자식을 받을 위젯을 돌려줌 - `target` 그대로."""
        target.setLayout(widget_cls(**args))
        return target

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.layout().addWidget(child)

    @classmethod
    def Space(cls, holder: QWidget, edge: int, gap: int, args: dict) -> None:
        """`holder` 배치의 가장자리, 간격. config `args` 에 적은 것은 그대로."""
        _lay = holder.layout()
        if "contentsMargins" not in args:
            _lay.setContentsMargins(edge, edge, edge, edge)
        if "spacing" not in args:
            _lay.setSpacing(gap)

    @classmethod
    def Menu_bar(cls, holder: QWidget) -> QMenuBar:
        """`holder` 배치의 메뉴 막대 - 없으면 만듦. 메뉴 막대는 Qt 배치에만."""
        _lay = holder.layout()
        _bar = _lay.menuBar()
        if _bar is None:
            _bar = QMenuBar()
            _lay.setMenuBar(_bar)
        return _bar


class Box_Adapter(Layout_Adapter):
    """세로, 가로 배치 - `stretch`, `align`."""

    PLACE = frozenset({"stretch", "align"})

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        _stretch = _int(place.get("stretch", 0), "stretch")
        _flag = _align(place["align"]) if "align" in place else Qt.AlignmentFlag(0)
        holder.layout().addWidget(child, _stretch, _flag)

    @classmethod
    def Vertical(cls, holder: QWidget) -> bool:
        """세로 배치인가."""
        return holder.layout().direction() in (QBoxLayout.Direction.TopToBottom, QBoxLayout.Direction.BottomToTop)


class Form_Adapter(Layout_Adapter):
    """줄 배치 - `label` 이 있으면 이름표 + 자식 한 줄, 없으면 자식만."""

    PLACE = frozenset({"label"})

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        if "label" not in place:
            holder.layout().addRow(child)
            return
        if not isinstance(place["label"], str):
            raise TypeError(f"label must be text - got {place['label']!r}")
        holder.layout().addRow(place["label"], child)


class Grid_Adapter(Layout_Adapter):
    """격자 배치 - `row`, `col` 은 반드시, `row_span`, `col_span`, `align` 은 골라서."""

    PLACE = frozenset({"row", "col", "row_span", "col_span", "align"})

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        _lost = [_k for _k in ("row", "col") if _k not in place]
        if _lost:
            raise ValueError(f"grid place needs {_lost}")
        _flag = _align(place["align"]) if "align" in place else Qt.AlignmentFlag(0)
        holder.layout().addWidget(
            child,
            _int(place["row"], "row"),
            _int(place["col"], "col"),
            _int(place.get("row_span", 1), "row_span"),
            _int(place.get("col_span", 1), "col_span"),
            _flag,
        )


class Splitter_Adapter(Adapter):
    """나눔 막대 - 단순 인자 `vertical`, 자식의 `stretch`."""

    ARGS = {"vertical": False}
    PLACE = frozenset({"stretch"})

    @classmethod
    def Apply(cls, widget: QWidget, own: dict) -> None:
        if not isinstance(own["vertical"], bool):
            raise TypeError(f"vertical must be true or false - got {own['vertical']!r}")
        widget.setOrientation(Qt.Orientation.Vertical if own["vertical"] else Qt.Orientation.Horizontal)

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.addWidget(child)
        if "stretch" in place:
            holder.setStretchFactor(holder.count() - 1, _int(place["stretch"], "stretch"))

    @classmethod
    def Vertical(cls, holder: QWidget) -> bool:
        """세로로 나누나."""
        return holder.orientation() == Qt.Orientation.Vertical


class Tab_Adapter(Adapter):
    """탭 - 단순 인자 `tabs`(탭 자리), 탭 글자는 자식의 `title`, 자식의 `tooltip`."""

    ARGS = {"tabs": "top"}
    PLACE = frozenset({"tooltip"})

    @classmethod
    def Apply(cls, widget: QWidget, own: dict) -> None:
        if own["tabs"] not in _TABS:
            raise ValueError(f"tabs {own['tabs']!r} - known {list(_TABS)}")
        widget.setTabPosition(_TABS[own["tabs"]])

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        _at = holder.addTab(child, title)
        if "tooltip" in place:
            if not isinstance(place["tooltip"], str):
                raise TypeError(f"tooltip must be text - got {place['tooltip']!r}")
            holder.setTabToolTip(_at, place["tooltip"])


#: Qt 클래스 -> adapter. 찾기는 클래스의 MRO 차례 - 가까운 것이 먼저. 쓰는 곳이 생길 때 더함.
TABLE: dict[type, type[Adapter]] = {
    QBoxLayout: Box_Adapter,
    QFormLayout: Form_Adapter,
    QGridLayout: Grid_Adapter,
    QLayout: Layout_Adapter,
    QSplitter: Splitter_Adapter,
    QTabWidget: Tab_Adapter,
}
