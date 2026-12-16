"""일을 돌리는 기능 - 일을 작업 스레드에서 돌리고, 끝나면 결과를 신호로."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal
from python_toolbox.constant import Code, Result
from python_toolbox.flow import Run_Code

from ._progress import Progress

__all__ = ["Runner"]


class Runner(QObject):
    """일 하나를 작업 스레드에서. 위젯, job 을 모름 - 잠금은 `busy`, 진행은 `progress`, 결과는 `finished`.

    Attributes:
        progress: 진행 받기 - 시작과 끝을 여기서 부름, 도는 동안의 진행은 일이나 잇는 쪽이 넘김
        busy: 도는 동안 참 - 잇는 쪽이 잠금
        finished: 일이 끝남 - 일의 반환값. 일이 예외로 끝나면 안 남
    """

    busy = Signal(bool)
    finished = Signal(object)
    _done = Signal(object)
    _failed = Signal(str)

    def __init__(self, progress: Progress | None = None, parent: QObject | None = None) -> None:
        """Args:
        progress: 진행 받기. 비면 새로 지음.
        parent: Qt 부모.
        """
        super().__init__(parent)
        self.progress = Progress(self) if progress is None else progress
        self._done.connect(self._on_done)
        self._failed.connect(self._on_failed)
        self._stop: Callable[[], Any] | None = None
        self._running = False

    @property
    def running(self) -> bool:
        """`Start` 뒤 아직 끝나지 않음."""
        return self._running

    def Start(self, work: Callable[[], Any], stop: Callable[[], Any] | None = None, total: int = 0) -> None:
        """일을 작업 스레드에서 돌림.

        Args:
            work: 일 - 반환값이 `finished` 로 감.
            stop: 멈춤 요청 때 부를 것. 비면 멈추지 못함.
            total: 진행의 전체 - `progress.Begin` 그대로.

        Raises:
            RuntimeError: 앞의 일이 아직 안 끝남.
        """
        if self._running:
            raise RuntimeError("runner already running")
        self._running, self._stop = True, stop
        self.busy.emit(True)
        self.progress.Begin(total)
        threading.Thread(target=self._work, args=(work,), name="runner", daemon=True).start()

    def Request_stop(self) -> None:
        """멈춤 요청 - 도는 중이면 `stop` 을 부름. 끝내는 것은 일."""
        if self._running and self._stop is not None:
            self._stop()

    def Summary(self, result: Any) -> tuple[int, str]:
        """일의 반환값 -> 진행 끝의 `(코드, 글)`. 0 은 정상 종료. 다르게 요약할 것은 하위 클래스.

        `Result` 면 그 코드, 사유. 키 -> `Result` dict 면 첫 실패의 코드(실패 없이 멈춤만 있으면 `STOPPED`)와 성공, 실패, 멈춤 수.
        그 밖은 정상.
        """
        if isinstance(result, Result):
            return int(result.code), result.reason
        if not (isinstance(result, dict) and result and all(isinstance(_r, Result) for _r in result.values())):
            return Code.OK, ""
        _failed = [_r for _r in result.values() if _r.code not in (Code.OK, Run_Code.STOPPED)]
        _stopped = sum(_r.code == Run_Code.STOPPED for _r in result.values())
        _text = f"키 {len(result)} - 성공 {len(result) - len(_failed) - _stopped}, 실패 {len(_failed)}, 멈춤 {_stopped}"
        if _failed:
            return int(_failed[0].code), _text
        return (int(Run_Code.STOPPED) if _stopped else int(Code.OK)), _text

    def _work(self, work: Callable[[], Any]) -> None:
        try:
            _result = work()
        except Exception as _e:  # noqa: BLE001 - 작업 스레드의 실패는 진행 끝으로 보임, 다시 던지면 아무도 못 받음
            self._failed.emit(f"{type(_e).__name__}: {_e}")
            return
        self._done.emit(_result)

    # ── 이 객체의 스레드 ──────────────────────────────────────────────────────
    def _on_done(self, result: Any) -> None:
        try:
            _code, _text = self.Summary(result)
        except Exception as _e:
            self._on_failed(f"{type(_e).__name__}: {_e}")
            raise
        self.progress.End(int(_code), _text)
        self._finish()
        self.finished.emit(result)

    def _on_failed(self, reason: str) -> None:
        self.progress.End(int(Code.FAILED), reason)
        self._finish()

    def _finish(self) -> None:
        self._running, self._stop = False, None
        self.busy.emit(False)
