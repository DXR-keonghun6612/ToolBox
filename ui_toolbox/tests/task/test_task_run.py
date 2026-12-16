"""일을 돌리는 기능 - 작업 스레드에서 일, 도는 동안 `busy`, 끝에 요약과 결과, 예외는 결과 없이 실패, 멈춤 요청은 `stop`.

입력 파일 없음. 일은 test 안의 함수 - 기다리는 일은 `threading.Event` 로 풂.
"""

from __future__ import annotations

import threading

import pytest
from PySide6.QtTest import QTest
from python_toolbox.constant import Code, Result
from python_toolbox.flow import Run_Code

from ui_toolbox.task._run import Runner

#: 기다리는 일이 스스로 풀릴 때까지(초) - 넘으면 test 가 실패로 봄.
LIMIT = 5.0


def _wait(ready, ms: int = 3000) -> None:
    """`ready()` 가 참이 될 때까지 이벤트를 돌림. 시간 안에 안 서면 실패."""
    for _ in range(ms // 10):
        if ready():
            return
        QTest.qWait(10)
    raise AssertionError("wait: condition not met in time")


class _Counted(Runner):
    def Summary(self, result):
        return (0, f"{len(result)} keys") if all(result.values()) else (3, "some failed")


def test_runner_flow():
    _r = Runner()
    _busy: list = []
    _done: list = []
    _ended: list = []
    _r.busy.connect(_busy.append)
    _r.finished.connect(_done.append)
    _r.progress.ended.connect(lambda _c, _m: _ended.append((_c, _m)))
    _main = threading.get_ident()

    # step : work in another thread - busy around it, default summary, result as is
    _seen: list = []
    _r.Start(lambda: (_seen.append(threading.get_ident()), {"a": 1})[1], total=1)
    assert _r.running and _busy == [True], "start: running, busy"
    _wait(lambda: not _r.running)
    assert _seen and _seen[0] != _main, "work: in a worker thread"
    assert _busy == [True, False] and _done == [{"a": 1}] and _ended == [(0, "")], "end: busy off, result, ok"

    # step : failure - no result, failed end with the reason
    def _boom():
        raise ValueError("boom")

    _r.Start(_boom)
    _wait(lambda: not _r.running)
    assert _done == [{"a": 1}], "fail: no result"
    assert _ended[-1][0] != 0 and _ended[-1][1] == "ValueError: boom", f"fail: reason {_ended[-1]}"

    # step : stop request - only while running, calls stop, a second start is refused
    _gate = threading.Event()
    _r.Start(lambda: _gate.wait(LIMIT) and "stopped", stop=_gate.set)
    with pytest.raises(RuntimeError):
        _r.Start(lambda: None)
    _r.Request_stop()
    _wait(lambda: not _r.running)
    assert _done[-1] == "stopped", "stop: work ended by the stop"
    _r.Request_stop()   # 안 돌 때는 아무 일 없음

    # step : default summary of results - a Result as is, key -> Result counted, the first failure's code or STOPPED
    _r.Start(lambda: Result(Code.FAILED, "why"))
    _wait(lambda: not _r.running)
    assert _ended[-1] == (int(Code.FAILED), "why"), f"summary: one result {_ended[-1]}"
    _r.Start(lambda: {"a": Result(Code.OK), "b": Result(Run_Code.STOPPED), "c": Result(Run_Code.LOCKED, "x")})
    _wait(lambda: not _r.running)
    assert _ended[-1] == (int(Run_Code.LOCKED), "키 3 - 성공 1, 실패 1, 멈춤 1"), f"summary: key results {_ended[-1]}"
    _r.Start(lambda: {"a": Result(Code.OK), "b": Result(Run_Code.STOPPED)})
    _wait(lambda: not _r.running)
    assert _ended[-1] == (int(Run_Code.STOPPED), "키 2 - 성공 1, 실패 0, 멈춤 1"), f"summary: stopped only {_ended[-1]}"

    # step : summary by a subclass - code and text from the result
    _c = _Counted()
    _c_ended: list = []
    _c.progress.ended.connect(lambda _cd, _m: _c_ended.append((_cd, _m)))
    _c.Start(lambda: {"a": True, "b": False})
    _wait(lambda: not _c.running)
    assert _c_ended == [(3, "some failed")], f"summary: subclass {_c_ended}"
