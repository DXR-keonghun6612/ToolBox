"""머리 줄 - `Head`. 한 줄에 제목, 구분선, 오른쪽 끝 자식.

- 구분선은 비공개 `Line` - 종류는 인자 `line`, 꾸밈은 QSS `Head Line`
- config 의 자식은 `Head_adapter` 로 받음 - 오른쪽 끝에 차례로. 클래스 속성 `ADAPTER`
- 제목은 인자 `title` - node `title` 은 부모의 adapter 가 읽는 것이라 따로
- 배치는 `_row` 하나 - 파생(`Fold`)이 `_arrange` 로 그 줄을 제 배치 안에 둠
"""

from __future__ import annotations

from typing import ClassVar

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLayout, QWidget

from ..form._line import Line
from ._adapter import Adapter

__all__ = ["Head", "Head_adapter"]


class Head_adapter(Adapter):
    """config 의 자식을 머리 줄 오른쪽 끝에 차례로."""

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.add(child)


class Head(QWidget):
    """머리 줄 하나."""

    #: config 의 자식을 받는 법.
    ADAPTER: ClassVar[type[Adapter]] = Head_adapter

    def __init__(self, title: str = "", line: str = "thin", parent: QWidget | None = None) -> None:
        """Args:
        title: 제목. 비면 제목 칸 없음.
        line: 구분선 종류 - `Line` 의 `KINDS` 하나.
        parent: 부모 위젯.

        Raises:
            ValueError: 모르는 선 종류일 때.
        """
        super().__init__(parent)
        self._row = QHBoxLayout()
        self._row.setContentsMargins(0, 0, 0, 0)
        self._title = QLabel(title)
        self._title.setVisible(bool(title))
        self._line = Line(line)
        self._row.addWidget(self._title)
        self._row.addWidget(self._line, 1)
        self._arrange(self._row)

    def _arrange(self, row: QLayout) -> None:
        """머리 줄을 제 배치로 - 파생이 덮어 다른 배치 안에 둠."""
        self.setLayout(row)

    def add(self, child: QWidget) -> None:
        """오른쪽 끝에 하나 붙임."""
        self._row.addWidget(child)

    def lead(self, child: QWidget) -> None:
        """맨 앞에 하나 넣음 - 제목 앞. builder 가 접기 버튼을 넣는 자리."""
        self._row.insertWidget(0, child)

    def title(self) -> str:
        """제목."""
        return self._title.text()
