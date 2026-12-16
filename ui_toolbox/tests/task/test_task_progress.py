"""진행 받기 - 다른 스레드에서 받은 진행이 이 객체의 스레드에서 신호로 나고, 끝은 상태 글 뒤 `ended`, 다시 시작은 끝난 뒤만.

입력 파일 없음. 다른 스레드는 `threading.Thread` 하나.
"""

from __future__ import annotations

import threading

import pytest
from PySide6.QtTest import QTest

from ui_toolbox.task._progress import Progress


def _wait(ready, ms: int = 2000) -> None:
    """`ready()` 가 참이 될 때까지 이벤트를 돌림 - 다른 스레드의 신호가 이 스레드로 오게. 시간 안에 안 서면 실패."""
    for _ in range(ms // 10):
        if ready():
            return
        QTest.qWait(10)
    raise AssertionError("wait: condition not met in time")


def test_progress_flow():
    _p = Progress()
    _seen: dict[str, list] = {"begun": [], "counted": [], "lined": [], "stated": [], "ended": []}
    _threads: set[int] = set()
    for _name, _list in _seen.items():
        getattr(_p, _name).connect(lambda *_a, _l=_list: (_l.append(_a), _threads.add(threading.get_ident())))

    # step : begin - begun, count from zero, a running state
    _p.Begin(3)
    assert _p.running and _seen["begun"] == [(3,)], "begin: begun with the total"
    assert _seen["counted"][0] == (0, 3, "시작"), "begin: count from zero"
    assert _seen["stated"][-1][0].startswith("도는 중"), "begin: running state"
    with pytest.raises(RuntimeError):
        _p.Begin()

    # step : report, line, record, end from another thread - signals in this thread, end after the last state
    def _work() -> None:
        for _i in range(3):
            _p.Line(f"key {_i} done")
            _p.Report(_i + 1, 3, f"key {_i}")
        _p.Record({"time": "t", "level": "INFO", "name": "job.a", "message": "key ended"})
        _p.End(0, "3 keys")

    threading.Thread(target=_work).start()
    _wait(lambda: not _p.running)
    assert [_l for (_l,) in _seen["lined"]] == ["key 0 done", "key 1 done", "key 2 done", "t INFO job.a - key ended"], \
        "end: log lines"
    assert _seen["counted"][-1] == (3, 3, ""), "end: last count"
    assert _seen["stated"][-1] == ("끝 - 성공 · 3 / 3 · 3 keys",), f"end: summary {_seen['stated'][-1]}"
    assert _seen["ended"] == [(0, "3 keys")], "end: ended with code, message"
    assert _threads == {threading.get_ident()}, "end: signals in this thread"

    # step : record of a key line - the run's progress counts, other records are lines only
    _p.Begin(2)
    _p.Record({"time": "t", "level": "INFO", "name": "job.a", "message": "working"})
    _p.Record({"time": "t", "level": "INFO", "name": "job.a", "message": "key ended", "done": 1, "total": 2})
    _p.End(0)
    _wait(lambda: not _p.running)
    assert _seen["counted"][-2:] == [(0, 2, "시작"), (1, 2, "")], f"record: only the key line counts {_seen['counted']}"

    # step : unknown total - a failed end fills the count and keeps the reason
    _p.Begin()
    _p.End(2, "stopped")
    _wait(lambda: not _p.running)
    assert _seen["counted"][-1] == (1, 1, ""), "fail: count filled for an unknown total"
    assert _seen["stated"][-1][0].startswith("끝 - 실패 2") and _seen["stated"][-1][0].endswith("stopped"), \
        "fail: code, message"
