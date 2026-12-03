"""section - 구역 하나. `Head` 에 아래 영역 하나를 더함.

- config 의 자식은 `Section_adapter` 로 - `place.slot` 이 `head` 면 머리 줄 오른쪽 끝, 없으면 아래 영역
- 접는 법(버튼, 크기 계산)은 모름 - 아래 영역 숨기기와 그 알림 `folded` 만. 접기는 부모의 adapter 가 붙임
- 여럿을 쌓는 것은 부모 상자(`QSplitter`, `QVBoxLayout`)
"""

from __future__ import annotations

from typing import ClassVar

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLayout, QVBoxLayout, QWidget

from ._adapter import Adapter
from ._head import Head, Head_adapter

__all__ = ["SLOTS", "Section", "Section_adapter"]

#: 자식을 놓을 자리 - `place.slot` 의 값.
SLOTS = ("head", "body")


class Section_adapter(Head_adapter):
    """config 의 자식 - `place.slot` 이 `head` 면 머리 줄 오른쪽 끝, 없거나 `body` 면 아래 영역."""

    PLACE = frozenset({"slot"})

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        _slot = place.get("slot", "body")
        if _slot not in SLOTS:
            raise ValueError(f"slot {_slot!r} - known {list(SLOTS)}")
        if _slot == "head":
            holder.add(child)
        else:
            holder.add_body(child)


class Section(Head):
    """구역 하나 - 머리 줄 + 아래 영역.

    Attributes:
        folded: 아래 영역을 숨기거나 보임 - 숨김 참.
    """

    #: config 의 자식을 받는 법.
    ADAPTER: ClassVar[type[Adapter]] = Section_adapter

    folded = Signal(bool)

    def __init__(self, title: str = "", line: str = "thin", tooltip: str = "", parent: QWidget | None = None) -> None:
        """Args:
        title: 제목.
        line: 구분선 종류 - `Line` 의 `KINDS` 하나.
        tooltip: 구역 툴팁. 비면 없음.
        parent: 부모 위젯.

        Raises:
            ValueError: 모르는 선 종류일 때.
            TypeError: `tooltip` 이 글자가 아닐 때.
        """
        if not isinstance(tooltip, str):
            raise TypeError(f"tooltip must be text - got {tooltip!r}")
        super().__init__(title, line, parent)
        self.setToolTip(tooltip)

    def _arrange(self, row: QLayout) -> None:
        """머리 줄, 그 아래 영역."""
        self._body = QWidget()
        self._body_lay = QVBoxLayout(self._body)
        self._body_lay.setContentsMargins(0, 0, 0, 0)
        _lay = QVBoxLayout(self)
        _lay.setContentsMargins(0, 0, 0, 0)
        _lay.setSpacing(0)
        _lay.addLayout(row)
        _lay.addWidget(self._body, 1)

    def add_body(self, child: QWidget) -> None:
        """아래 영역 끝에 하나 붙임."""
        self._body_lay.addWidget(child)

    def set_folded(self, folded: bool) -> None:
        """아래 영역을 숨기거나 보임. 바뀌면 `folded` 가 남."""
        if folded == self.is_folded():
            return
        self._body.setHidden(folded)
        self.folded.emit(folded)

    def is_folded(self) -> bool:
        """아래 영역을 숨겼나 - 부모가 안 보여도 이 구역의 상태로."""
        return self._body.isHidden()

    def head_height(self) -> int:
        """머리 줄 높이 - 접힌 구역의 크기."""
        return self._row.sizeHint().height()
