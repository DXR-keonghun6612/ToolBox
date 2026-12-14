"""진행 popup - 시작하면 뜨고, 작업 스레드의 진행 · 로그가 화면에, 끝나면 닫기가 켜짐, logger 기록은 로그 칸에,
멈춤은 `stop` 을 부르고 일이 끝냄, import 만으로 config 의 link 로 지음.

입력 `tests/resource/pages/progress.yaml` : main root - link `run`(Progress_Popup, 제목, 크기). 일은 테스트 안의 함수.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import pytest
from PySide6.QtTest import QTest
from python_toolbox.config import Config_Space

from ui_toolbox.builder import Fill, Node
from ui_toolbox.frame._main import Main
from ui_toolbox.pages.progress import Progress_Popup
from ui_toolbox.task._record import Record_Handler

_RESOURCE = Path(__file__).parents[1] / "resource" / "pages" / "progress.yaml"


def _wait(ready, ms: int = 2000) -> None:
    """`ready()` 가 참이 될 때까지 이벤트를 돌림 - 다른 스레드의 신호가 GUI 스레드로 오게. 시간 안에 안 서면 실패."""
    for _ in range(ms // 10):
        if ready():
            return
        QTest.qWait(10)
    raise AssertionError("wait: condition not met in time")


def test_progress_popup_flow():
    _pop = Progress_Popup()
    _view, _row = _pop.items.view.items, _pop.items.buttons.items
    _busy: list = []
    _pop.runner.busy.connect(_busy.append)

    # step : built from its yaml - waiting, stop off
    assert _view.state.text() == "대기" and not _row.stop.isEnabled(), "build: waiting state"

    # step : start - shown, stop on, close off, log and bar from the work thread
    _gate = threading.Event()

    def _work() -> str:
        _gate.wait(2)
        for _i in range(3):
            _pop.runner.progress.Line(f"key {_i} done")
            _pop.runner.progress.Report(_i + 1, 3, f"key {_i}")
        return "3 keys"

    _pop.runner.Start(_work, total=3)
    with pytest.raises(RuntimeError):
        _pop.runner.Start(_work)
    QTest.qWait(10)
    assert _pop.isVisible() and _row.stop.isEnabled() and not _row.close.isEnabled(), "start: shown, stop on"
    _gate.set()
    _wait(lambda: not _pop.runner.running)
    assert _view.log.toPlainText().splitlines() == ["key 0 done", "key 1 done", "key 2 done"], "end: log lines"
    assert (_view.bar.value(), _view.bar.maximum()) == (3, 3), "end: bar"
    assert _view.state.text().startswith("끝 - 성공 · 3 / 3"), f"end: summary {_view.state.text()}"
    assert _row.close.isEnabled() and not _row.stop.isEnabled(), "end: close on"
    assert _busy == [True, False], f"end: busy for the connector's lock {_busy}"

    # step : record handler - a logger's records from the work thread as log lines
    _logger = logging.getLogger("job.test_progress_popup")
    _logger.setLevel(logging.INFO)
    _handler = Record_Handler(_pop.runner.progress.Record)
    _logger.addHandler(_handler)
    _pop.runner.Start(lambda: _logger.info("key ended"))
    _wait(lambda: not _pop.runner.running)
    _logger.removeHandler(_handler)
    assert _view.log.toPlainText().endswith("INFO job.test_progress_popup - key ended"), \
        f"record: logger line {_view.log.toPlainText()}"

    # step : stop button - calls stop once, the work ends as failed
    _stop = threading.Event()

    def _until_stopped() -> None:
        if not _stop.wait(2):
            raise TimeoutError("stop not requested")
        raise InterruptedError("stopped")

    _pop.runner.Start(_until_stopped, stop=_stop.set)
    _row.stop.click()
    assert not _row.stop.isEnabled(), "stop: button off after one click"
    _wait(lambda: not _pop.runner.running)
    assert _view.state.text().startswith("끝 - 실패") and _view.state.text().endswith("stopped"), \
        f"stop: failed with the reason {_view.state.text()}"
    _pop.close()

    # step : config link - in PAGES on import, args to the constructor
    _space = Config_Space()
    _space.Load(_RESOURCE)
    _w = Main()
    Fill(_w, Node.From_dict(_space.Get()))
    _run = _w.link.run
    assert isinstance(_run, Progress_Popup) and _run.windowTitle() == "Run", "link: Progress_Popup with title"
    assert (_run.width(), _run.height()) == (400, 300), "link: args to the constructor"
