"""진행 화면 - 진행 막대, 상태 줄, 로그 칸, 멈춤, 닫기. 작업을 모름 - 잇는 쪽이 `begin`, `report`, `line`, `record`, `end` 를 부름.

공개 메서드는 어느 스레드에서 불러도 됨 - 안에서 신호를 내고, 화면은 popup 이 사는 GUI 스레드에서 바뀜.
멈춤 버튼은 `stop_requested` 신호만 - 무엇을 멈출지는 잇는 쪽.
`end` 의 코드 0 은 정상 종료, 1 이상은 비정상 종료 - 글은 받은 그대로 상태 줄에, `result` 로 남고 `ended` 신호.
`record` 는 python_toolbox 기록 한 줄(`Json_formatter` 의 dict) - 로그 칸 한 줄. 기록을 보고 진행을 세는 것은 하위 클래스.
`Record_Handler` 는 logger 의 기록을 `record` 로 - 어느 스레드의 기록이든.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget
from python_toolbox.output.log import Json_formatter

from .. import component
from ._popup import Popup

__all__ = ["Progress_popup", "Record_Handler"]


class Progress_popup(Popup):
    """진행 하나를 보이는 popup. `begin` 부터 `end` 까지가 한 번.

    Attributes:
        bar: 진행 막대
        state: 상태 줄 - 지난 시간, 진행, 마지막 줄
        log: 로그 칸 - `line` 으로 받은 줄
        stop_requested: 멈춤 버튼을 누름
        ended: 끝남 - `end` 의 코드, 글. 화면을 고친 뒤
    """

    #: 상태 줄을 고치는 간격(ms).
    TICK_MS = 1000

    stop_requested = Signal()
    ended = Signal(int, str)
    _begun = Signal(object)
    _reported = Signal(int, int, str)
    _lined = Signal(str)
    _recorded = Signal(object)
    _ended = Signal(int, str)

    def __init__(self, modal: bool = False, size: list[int] | None = None, parent: QWidget | None = None) -> None:
        """Args:
        modal: 부모를 막나.
        size: 처음 크기 `(폭, 높이)`. 비면 Qt 기본.
        parent: 부모 위젯.
        """
        super().__init__(modal=modal, result=False, size=size, parent=parent)
        self.bar = component.REGISTRY.Get("Progress_bar")()
        self.state = QLabel()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self._stop = QPushButton("멈춤")
        self._close = QPushButton("닫기")
        self._stop.clicked.connect(self._on_stop)
        self._close.clicked.connect(self.close)
        _row = QHBoxLayout()
        _row.addStretch(1)
        _row.addWidget(self._stop)
        _row.addWidget(self._close)
        _lay = QVBoxLayout(self.body)
        _lay.setContentsMargins(0, 0, 0, 0)
        for _w in (self.bar, self.state, self.log):
            _lay.addWidget(_w, stretch=1 if _w is self.log else 0)
        _lay.addLayout(_row)

        self._tick = QTimer(self)
        self._tick.setInterval(self.TICK_MS)
        self._tick.timeout.connect(self._show_state)
        self._begun.connect(self._on_begin)
        self._reported.connect(self._on_report)
        self._lined.connect(self._on_line)
        self._recorded.connect(self._on_record)
        self._ended.connect(self._on_end)

        self._running = False
        self._result: tuple[int, str] | None = None
        self._locked: tuple[QWidget, ...] = ()
        self._started = 0.0
        self._last = ""
        self._done = self._total = 0
        self.state.setText("대기")
        self._stop.setEnabled(False)

    @property
    def running(self) -> bool:
        """`begin` 뒤 아직 `end` 가 안 옴."""
        return self._running

    @property
    def result(self) -> tuple[int, str] | None:
        """마지막 `end` 의 `(코드, 글)`. 도는 중이거나 아직 끝난 적이 없으면 None."""
        return self._result

    def begin(self, lock: tuple[QWidget, ...] = (), total: int = 0) -> None:
        """띄우고 시작. 로그와 진행을 비우고, `lock` 은 `end` 까지 잠금.

        Args:
            lock: `end` 까지 잠글 위젯.
            total: 진행의 전체. 0 이면 모름 - `report` 가 다시 줌.

        Raises:
            RuntimeError: 앞의 진행이 아직 안 끝남.
        """
        if self._running:
            raise RuntimeError("progress already running in this popup")
        self._running = True
        self._result = None
        self._begun.emit((tuple(lock), total))

    def report(self, done: int, total: int, text: str = "") -> None:
        """진행. `total <= 0` 은 전체를 모름. `text` 가 있으면 상태 줄의 마지막 줄로."""
        self._reported.emit(done, total, text)

    def line(self, text: str) -> None:
        """로그 칸에 한 줄."""
        self._lined.emit(text)

    def record(self, record: dict[str, Any]) -> None:
        """python_toolbox 기록 한 줄 - 로그 칸 한 줄."""
        self._recorded.emit(record)

    def end(self, code: int, message: str = "") -> None:
        """끝. 코드와 글을 상태 줄에, 잠금 풂, 닫기 켬.

        Args:
            code: 0 은 정상 종료, 1 이상은 비정상 종료.
            message: 0 이면 빈 글이나 정상 글, 1 이상이면 그 경고, 오류 글.
        """
        self._ended.emit(code, message)

    # ── GUI 스레드 ────────────────────────────────────────────────────────────
    def _on_begin(self, begun: tuple[tuple[QWidget, ...], int]) -> None:
        lock, _total = begun
        self.log.clear()
        self._last = ""
        self._done, self._total = 0, _total
        self._locked = lock
        for _w in self._locked:
            _w.setEnabled(False)
        self._stop.setEnabled(True)
        self._close.setEnabled(False)
        self._started = time.monotonic()
        self.bar.report(0, self._total, "시작")
        self.show()
        self._tick.start()
        self._show_state()

    def _on_report(self, done: int, total: int, text: str) -> None:
        self._done, self._total = done, total
        self.bar.report(done, total)
        if text:
            self._last = text

    def _on_line(self, text: str) -> None:
        self.log.appendPlainText(text)
        self._last = text

    def _on_end(self, code: int, message: str) -> None:
        self._tick.stop()
        for _w in self._locked:
            _w.setEnabled(True)
        self._locked = ()
        if self._total <= 0:
            self.bar.report(1, 1)
        _tail = f" · {message}" if message else ""
        _end = "성공" if code == 0 else f"실패 {code}"
        self.state.setText(f"끝 - {_end} · {self._progress_text()}{_tail}")
        self._stop.setEnabled(False)
        self._close.setEnabled(True)
        self._result = (code, message)
        self._running = False
        self.ended.emit(code, message)

    def _on_record(self, record: dict[str, Any]) -> None:
        self._on_line(f"{record.get('time', '')} {record.get('level', '')} {record.get('name', '')} - "
                      f"{record.get('message', '')}")

    # ── 안 ────────────────────────────────────────────────────────────────────
    def _progress_text(self) -> str:
        return f"{self._done} / {self._total}" if self._total > 0 else f"{self._done}"

    def _show_state(self) -> None:
        _spent = time.monotonic() - self._started
        self.state.setText(f"도는 중 · {_spent / 60:.0f}분 {_spent % 60:02.0f}초 · {self._progress_text()} · "
                           f"{self._last[:100]}")

    def _on_stop(self) -> None:
        self._stop.setEnabled(False)
        self.stop_requested.emit()


class Record_Handler(logging.Handler):
    """logging 기록 하나를 `Json_formatter` 의 dict 로 받는 쪽에 - 보통 `Progress_popup.record`.

    잇는 쪽이 logger 에 걸고 떼어 냄 - 작업 logger(`job`) 에 걸면 그 아래 job 의 기록이 다 옴.
    """

    def __init__(self, sink: Callable[[dict[str, Any]], Any]) -> None:
        """Args:
        sink: 기록 dict 를 받는 것.
        """
        super().__init__()
        self.setFormatter(Json_formatter())
        self._sink = sink

    def emit(self, record: logging.LogRecord) -> None:
        self._sink(json.loads(self.format(record)))
