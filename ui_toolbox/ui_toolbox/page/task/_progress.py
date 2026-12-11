"""진행 받기 - 한 번의 진행을 받아 상태를 세고, 보일 것을 신호로 냄."""

from __future__ import annotations

import time
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

__all__ = ["Progress"]


class Progress(QObject):
    """진행 하나. `begin` 부터 `end` 까지가 한 번. 위젯을 모름 - 보일 것은 신호.

    받는 메서드(`begin`, `report`, `line`, `record`, `end`)는 어느 스레드에서 불러도 됨 - 신호는 이 객체가 사는 스레드에서 남.

    Attributes:
        begun: 시작 - 전체 수(0 이면 모름)
        counted: 진행 - 처리한 수, 전체 수, 글
        lined: 로그 한 줄
        stated: 상태 글 - 도는 동안 `TICK_MS` 마다 지난 시간, 진행, 마지막 줄. 끝나면 끝 요약
        ended: 끝 - `end` 의 코드, 글. 상태 글을 낸 뒤
    """

    #: 상태 글을 내는 간격(ms).
    TICK_MS = 1000

    begun = Signal(int)
    counted = Signal(int, int, str)
    lined = Signal(str)
    stated = Signal(str)
    ended = Signal(int, str)
    _begin = Signal(int)
    _report = Signal(int, int, str)
    _line = Signal(str)
    _end = Signal(int, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._tick = QTimer(self)
        self._tick.setInterval(self.TICK_MS)
        self._tick.timeout.connect(self._state)
        self._begin.connect(self._on_begin)
        self._report.connect(self._on_report)
        self._line.connect(self._on_line)
        self._end.connect(self._on_end)
        self._running = False
        self._result: tuple[int, str] | None = None
        self._started = 0.0
        self._last = ""
        self._done = self._total = 0

    @property
    def running(self) -> bool:
        """`begin` 뒤 아직 `end` 가 안 옴."""
        return self._running

    @property
    def result(self) -> tuple[int, str] | None:
        """마지막 `end` 의 `(코드, 글)`. 도는 중이거나 아직 끝난 적이 없으면 None."""
        return self._result

    def begin(self, total: int = 0) -> None:
        """시작.

        Args:
            total: 진행의 전체. 0 이면 모름 - `report` 가 다시 줌.

        Raises:
            RuntimeError: 앞의 진행이 아직 안 끝남.
        """
        if self._running:
            raise RuntimeError("progress already running")
        self._running = True
        self._result = None
        self._begin.emit(total)

    def report(self, done: int, total: int, text: str = "") -> None:
        """진행. `total <= 0` 은 전체를 모름. `text` 가 있으면 상태 글의 마지막 줄로."""
        self._report.emit(done, total, text)

    def line(self, text: str) -> None:
        """로그 한 줄."""
        self._line.emit(text)

    def record(self, record: dict[str, Any]) -> None:
        """python_toolbox 기록 한 줄(`Json_formatter` 의 dict) - 로그 한 줄. 기록으로 진행을 세는 것은 하위 클래스."""
        self.line(f"{record.get('time', '')} {record.get('level', '')} {record.get('name', '')} - "
                  f"{record.get('message', '')}")

    def end(self, code: int, message: str = "") -> None:
        """끝.

        Args:
            code: 0 은 정상 종료, 1 이상은 비정상 종료.
            message: 0 이면 빈 글이나 정상 글, 1 이상이면 그 경고, 오류 글.
        """
        self._end.emit(code, message)

    # ── 이 객체의 스레드 ──────────────────────────────────────────────────────
    def _on_begin(self, total: int) -> None:
        self._last = ""
        self._done, self._total = 0, total
        self._started = time.monotonic()
        self.begun.emit(total)
        self.counted.emit(0, total, "시작")
        self._tick.start()
        self._state()

    def _on_report(self, done: int, total: int, text: str) -> None:
        self._done, self._total = done, total
        self.counted.emit(done, total, "")
        if text:
            self._last = text

    def _on_line(self, text: str) -> None:
        self._last = text
        self.lined.emit(text)

    def _on_end(self, code: int, message: str) -> None:
        self._tick.stop()
        if self._total <= 0:
            self.counted.emit(1, 1, "")
        _tail = f" · {message}" if message else ""
        _end = "성공" if code == 0 else f"실패 {code}"
        self._result = (code, message)
        self._running = False
        self.stated.emit(f"끝 - {_end} · {self._count()}{_tail}")
        self.ended.emit(code, message)

    def _count(self) -> str:
        return f"{self._done} / {self._total}" if self._total > 0 else f"{self._done}"

    def _state(self) -> None:
        _spent = time.monotonic() - self._started
        self.stated.emit(f"도는 중 · {_spent / 60:.0f}분 {_spent % 60:02.0f}초 · {self._count()} · {self._last[:100]}")
