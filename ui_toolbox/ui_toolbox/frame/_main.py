"""main 틀 - root 창 하나. config 를 모름."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtWidgets import QMainWindow, QWidget

__all__ = ["Main"]


class Main(QMainWindow):
    """root 창 하나 - 닫힐 때 멈출 것을 모아 둠. 채우기, 상태, 연결은 상속한 쪽."""

    def __init__(self, size: list[int] | None = None, parent: QWidget | None = None) -> None:
        """Args:
        size: 처음 크기 `(폭, 높이)`. 비면 Qt 기본.
        parent: 부모 위젯.

        Raises:
            ValueError: `size` 가 둘이 아닐 때.
        """
        if size is not None and len(size) != 2:
            raise ValueError(f"size must be (width, height) - got {size!r}")
        super().__init__(parent)
        if size is not None:
            self.resize(*size)
        self._stops: list[Callable[[], Any]] = []

    def On_close(self, stop: Callable[[], Any]) -> None:
        """창이 닫힐 때 부를 것 - 감시, 타이머, 프로세스 멈춤. 넣은 차례로 부름."""
        self._stops.append(stop)

    def closeEvent(self, event) -> None:
        for _stop in self._stops:
            _stop()
        super().closeEvent(event)
