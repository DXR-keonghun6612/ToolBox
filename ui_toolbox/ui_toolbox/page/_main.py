"""main 틀 - root 창 하나. config 를 모름."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtWidgets import QMainWindow

__all__ = ["Main"]


class Main(QMainWindow):
    """root 창 하나 - 닫힐 때 멈출 것을 모아 둠. 채우기, 상태, 연결은 상속한 쪽."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._stops: list[Callable[[], Any]] = []

    def on_close(self, stop: Callable[[], Any]) -> None:
        """창이 닫힐 때 부를 것 - 감시, 타이머, 프로세스 멈춤. 넣은 차례로 부름."""
        self._stops.append(stop)

    def closeEvent(self, event) -> None:
        for _stop in self._stops:
            _stop()
        super().closeEvent(event)
