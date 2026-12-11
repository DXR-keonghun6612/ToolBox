"""구분선 - `Line`. 종류 넷, 가로 또는 세로. 값 없음 - 그리기만.

- 종류는 인자 `kind` - `blank`(선 없이 자리만), `dash`, `thick`, `thin`. Qt 속성 `kind` 로도 둠 - QSS 가 `Line[kind="thick"]` 로 고름
- 굵기는 Qt 속성 `line_width`(px) - QSS `qproperty-line_width` 가 덮음. 기본값은 종류마다 `WIDTHS`
- 색은 QSS `color` - palette 의 글자 색으로 그림
- 선 방향으로 늘어남, 그 직각 방향은 굵기로 고정
"""

from __future__ import annotations

from PySide6.QtCore import Property, QPointF, Qt
from PySide6.QtGui import QPainter, QPalette, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

__all__ = ["KINDS", "Line", "WIDTHS"]

#: 선 종류.
KINDS = ("blank", "dash", "thick", "thin")

#: 종류마다 굵기 기본값(px) - QSS `qproperty-line_width` 가 덮음.
WIDTHS = {"blank": 1, "dash": 1, "thick": 3, "thin": 1}


class Line(QWidget):
    """구분선 하나."""

    def __init__(self, kind: str = "thin", vertical: bool = False, parent: QWidget | None = None) -> None:
        """Args:
        kind: 선 종류 - `KINDS` 하나.
        vertical: 세로 선인가. 거짓이면 가로.
        parent: 부모 위젯.

        Raises:
            ValueError: 모르는 종류일 때.
            TypeError: `vertical` 이 참거짓이 아닐 때.
        """
        if kind not in KINDS:
            raise ValueError(f"line kind {kind!r} - known {list(KINDS)}")
        if not isinstance(vertical, bool):
            raise TypeError(f"vertical must be true or false - got {vertical!r}")
        super().__init__(parent)
        self._kind = kind
        self._vertical = vertical
        self._width = WIDTHS[kind]
        self._fit()

    def _get_kind(self) -> str:
        return self._kind

    #: 선 종류 - QSS 의 고르기에 씀. 읽기만.
    kind = Property(str, _get_kind)

    def _get_width(self) -> int:
        return self._width

    def _set_width(self, value: int) -> None:
        self._width = value
        self._fit()
        self.update()

    #: 굵기(px) - QSS `qproperty-line_width` 로 덮음.
    line_width = Property(int, _get_width, _set_width)

    def _fit(self) -> None:
        """직각 방향 크기를 굵기로 못박고 선 방향으로 늘림."""
        if self._vertical:
            self.setFixedWidth(self._width)
            self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        else:
            self.setFixedHeight(self._width)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, event) -> None:
        if self._kind == "blank":
            return
        _style = Qt.PenStyle.DashLine if self._kind == "dash" else Qt.PenStyle.SolidLine
        _pen = QPen(self.palette().color(QPalette.ColorRole.WindowText), self._width, _style)
        _pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        _painter = QPainter(self)
        _painter.setPen(_pen)
        _mid = self._width / 2
        if self._vertical:
            _painter.drawLine(QPointF(_mid, 0), QPointF(_mid, self.height()))
        else:
            _painter.drawLine(QPointF(0, _mid), QPointF(self.width(), _mid))
        _painter.end()
