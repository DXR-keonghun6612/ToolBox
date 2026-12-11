"""묶음 - 안의 control 값을 `{key: 값}` 으로 읽고 씀. 자체가 control 계약을 따름."""

from __future__ import annotations

from typing import Any, ClassVar

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QWidget

from ..layout._adapter import Adapter

__all__ = ["Control_group", "Group_adapter"]


class Group_adapter(Adapter):
    """config 의 자식 - 줄마다 `title` 과 자식. key 는 자식의 `objectName`(builder 가 node key 로 둠)."""

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.add(child.objectName(), child, title)


class Control_group(QWidget):
    """control 여럿의 묶음 - 값은 `{key: 값}`. key 는 설정의 field 이름으로 쓰임.

    control 계약(`value`, `set_value`, `value_changed`)이 없는 자식은 놓기만 하고 값에 안 듦.

    Attributes:
        value_changed: 안의 control 하나가 바뀜 - 바뀐 뒤의 전체 값
    """

    #: config 의 자식을 받는 법.
    ADAPTER: ClassVar[type[Adapter]] = Group_adapter

    value_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controls: dict[str, QWidget] = {}
        QFormLayout(self)

    def add(self, key: str, widget: QWidget, title: str = "") -> None:
        """줄 하나 - `title` 과 위젯. control 이면 `key` 로 값에 듦.

        Raises:
            KeyError: 이미 있는 key 일 때.
        """
        if key in self._controls:
            raise KeyError(f"{key!r} is already in the group")
        self.layout().addRow(title, widget)
        if all(hasattr(widget, _a) for _a in ("value", "set_value", "value_changed")):
            self._controls[key] = widget
            widget.value_changed.connect(lambda *_: self.value_changed.emit(self.value()))

    def value(self) -> dict[str, Any]:
        """안의 control 값 - 넣은 차례."""
        return {_k: _w.value() for _k, _w in self._controls.items()}

    def set_value(self, value: dict[str, Any]) -> None:
        """준 key 의 control 만 채움, 신호 안 냄.

        Raises:
            TypeError: `value` 가 dict 가 아닐 때.
            KeyError: 묶음에 없는 key 일 때.
        """
        if not isinstance(value, dict):
            raise TypeError(f"group value must be a dict - got {type(value).__name__}")
        _lost = [_k for _k in value if _k not in self._controls]
        if _lost:
            raise KeyError(f"not in the group: {_lost}")
        for _k, _v in value.items():
            self._controls[_k].set_value(_v)
