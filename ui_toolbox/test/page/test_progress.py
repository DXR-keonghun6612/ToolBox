"""진행 화면 - begin 으로 잠그고, 다른 스레드에서 온 report, line, end 가 GUI 스레드에서 보이고, 끝은 `ended` 신호,
logger 기록은 `Record_Handler` 로 로그 칸에, 멈춤은 신호만, config 의 link.

입력 `test/resource/page/progress.yaml` : link `run`(Progress_popup, 제목, 크기). 다른 스레드는 `threading.Thread` 하나.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton, QWidget
from python_toolbox.config import Config_Space

from ui_toolbox.builder import Fill, Node
from ui_toolbox.page._progress import Progress_popup
from ui_toolbox.page.task._record import Record_Handler

_RESOURCE = Path(__file__).parents[1] / "resource" / "page" / "progress.yaml"


def _wait(ready, ms: int = 2000) -> None:
    """`ready()` 가 참이 될 때까지 이벤트를 돌림 - 다른 스레드의 신호가 GUI 스레드로 오게. 시간 안에 안 서면 실패."""
    for _ in range(ms // 10):
        if ready():
            return
        QTest.qWait(10)
    raise AssertionError("wait: condition not met in time")


def test_progress_popup_flow():
    _pop = Progress_popup()
    _target = QPushButton("lock me")

    # step : begin - locked, stop on, close off
    _pop.begin(lock=(_target,))
    assert not _target.isEnabled() and _pop._stop.isEnabled() and not _pop._close.isEnabled(), "begin: locked"
    with pytest.raises(RuntimeError):
        _pop.begin()

    # step : report, line, end from another thread - shown in the GUI thread
    _seen_thread: list = []
    _ended: list = []
    _pop._lined.connect(lambda _t: _seen_thread.append(threading.get_ident()))
    _pop.ended.connect(lambda _c, _m: _ended.append((_c, _m, _pop.running)))

    def _work() -> None:
        for _i in range(3):
            _pop.line(f"key {_i} done")
            _pop.report(_i + 1, 3, f"key {_i}")
        _pop.end(0, "3 keys")

    threading.Thread(target=_work).start()
    _wait(lambda: not _pop.running)
    assert _pop.log.toPlainText().splitlines() == ["key 0 done", "key 1 done", "key 2 done"], "end: log lines"
    assert (_pop.bar.value(), _pop.bar.maximum()) == (3, 3), "end: bar"
    assert _target.isEnabled() and _pop._close.isEnabled() and not _pop._stop.isEnabled(), "end: unlocked"
    assert _pop.state.text() == "끝 - 성공 · 3 / 3 · 3 keys", f"end: summary {_pop.state.text()}"
    assert set(_seen_thread) == {threading.get_ident()}, "end: received in the GUI thread"
    assert _ended == [(0, "3 keys", False)], f"end: ended signal after the screen {_ended}"

    # step : record handler - a logger's records from another thread as log lines, removed by the connector
    _logger = logging.getLogger("job.test_progress")
    _logger.setLevel(logging.INFO)
    _handler = Record_Handler(_pop.record)
    _logger.addHandler(_handler)
    _pop.begin()
    threading.Thread(target=lambda: (_logger.info("key ended"), _pop.end(0))).start()
    _wait(lambda: not _pop.running)
    _logger.removeHandler(_handler)
    assert _pop.log.toPlainText().endswith("INFO job.test_progress - key ended"), \
        f"record: logger line {_pop.log.toPlainText()}"

    # step : stop button only signals - the connector decides, then ends as failed
    _asked: list = []
    _pop.stop_requested.connect(lambda: _asked.append(True))
    _pop.begin()
    _pop._stop.click()
    assert _asked == [True] and not _pop._stop.isEnabled(), "stop: signal once"
    _pop.end(2, "stopped")
    _wait(lambda: not _pop.running)
    assert _pop.state.text().startswith("끝 - 실패 2") and _pop.state.text().endswith("stopped"), "stop: code, message"
    _pop.close()

    # step : config link - popup class by name, args to the constructor
    _space = Config_Space()
    _space.Load(_RESOURCE)
    _w = QWidget()
    Fill(_w, Node.From_dict(_space.Get()))
    _run = _w.link.run
    assert isinstance(_run, Progress_popup) and _run.windowTitle() == "Run", "link: Progress_popup with title"
    assert (_run.width(), _run.height()) == (400, 300), "link: args to the constructor"
