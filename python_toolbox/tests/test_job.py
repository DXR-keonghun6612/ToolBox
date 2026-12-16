"""flow - meta 트리로 job 을 지어 멤버로 쥐고, 키마다 state 를 얻어 일하고 성공하면 바뀐 field 를 씀. 차례 목록(`ORDER`)과
결과로 부모 state 덮어쓰기, `INPUTS` 로 부모 state 에서 입력 가져오기, 쥔 state 그대로 쓰기와 `Clear`, 저장 flag, 종료 상태(돌려준
`Result`, `Job_Error`, 예외), 키 줄의 진행 수(`DONE`, `TOTAL`), 잠금, 멈춤, 워커, 워커 하나의 프로세스(`isolate`), 멈춤 신호(하위
job 의 `Work`, 워커까지), CLI.

입력 `tests/resource/flow/`
- `meta.yaml` : `workspace: .`, `save_root: out`, `log`(`DEBUG`, JSON `events.jsonl`), `steps` 셋
  - `train` : `file@./train.yaml` - 등록한 job, 설정 `test_job`(`epochs: 3`), 기능 설정 `model`, 단순한 값 `tag`
  - `region` : 등록한 job - 선언한 하위 job `segment` 에 기능 설정 `model`
  - `group` : 등록 안 한 이름 - 하위 job(`coded`)만 가진 job. 차례 목록이 없어 test 가 객체에 줌
- `model.yaml` : `test_model` - `patch: 32`, `depth: 50`
job, state 는 `tests/support/_jobs.py` - 워커가 다시 import 함.

workspace 는 빈 폴더(`tmp_path`) - cwd 를 거기로 옮김. 저장 바탕은 `out/`, 키 state 는 `out/<경로>/<키>/`.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from support._jobs import Custom_Code, Half, Model_Config, Pid_Write, Region_State, Segment, Stop_Wait

from python_toolbox.constant import Code, Result
from python_toolbox.flow import DONE, LOCK_FILE, TOTAL, Build, Main, Run, Run_Code, Stop_signal
from python_toolbox.flow.job import Job
from python_toolbox.output.log import LOG_DIR, Detach
from python_toolbox.system import File_Lock

_RES = Path(__file__).parent / "resource" / "flow"
_OK = Result(Code.OK)


def _Counts(records: list[logging.LogRecord], logger: str) -> list[tuple[int, int]]:
    """그 logger 의 키 줄마다 `(DONE, TOTAL)` - 나온 차례."""
    return [(getattr(_r, DONE), getattr(_r, TOTAL)) for _r in records
            if _r.name == logger and _r.getMessage() in ("key ended", "key failed")]


def _State(folder: Path) -> Region_State:
    _state = Region_State()
    _state.Load(folder)
    return _state


def _Stop_while_working(
    run: Callable[[Any], dict[str, Result]], folder: Path, started: list[str], step: str
) -> dict[str, Result]:
    """`run(신호)` 를 스레드로 돌리고 `started` 키가 일을 시작하면(`<folder>/<키>.pid`) 신호를 세워 그 결과."""
    _signal = Stop_signal()
    _got: dict[str, Result] = {}
    _thread = threading.Thread(target=lambda: _got.update(run(_signal)))
    _thread.start()
    _until = time.monotonic() + Stop_Wait.LIMIT / 2
    while not all((folder / f"{_k}.pid").is_file() for _k in started):
        assert time.monotonic() < _until, f"{step}: work did not start"
        time.sleep(0.05)
    _signal.set()
    _thread.join(Stop_Wait.LIMIT / 2)
    assert not _thread.is_alive(), f"{step}: run did not end on the signal"
    return _got


def test_job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.chdir(tmp_path)
    _file = str(_RES / "meta.yaml")
    _out = tmp_path / "out"

    # step : build - the tree as members in meta order, classes by declaration, by name, or plain
    _top = Build(_file, ["steps.train.meta.model.patch=64"])
    _steps = [_s.name for _s in _top.steps]
    assert _top.save_root == _out, "build: save root under the workspace"
    assert _steps == ["train", "region", "group"], "build: top steps in meta order"
    _region = _top.region
    assert type(_region.segment) is Segment, "build: declared step class"
    assert _region.segment.save_root == _out / "region" / "segment", "build: place by the tree path"
    assert _region.segment.log.name == "job.region.segment", "build: logger under the parent"
    assert type(_top.group) is Job, "build: plain group for a name not registered"
    assert _top.group.coded.name == "group/coded", "build: step under the group"
    _model = _top.train.functions["model"]
    assert type(_model) is Model_Config, "build: function config by config_type"
    assert _model.patch == 64, "build: function config overridden"

    # step : a leaf - its key folder, function configs and plain values reach Work
    assert Run(_top.train, ["k"]) == {"k": _OK}, "leaf: ok"
    assert (_out / "train" / "k" / "done.txt").read_text() == "3 64 v1", "leaf: values reached Work"

    # step : a step alone - asks the parent for its state, takes the input field, writes changed fields
    Region_State(mesh="abc").Save(_out / "region" / "P1")
    assert Run(_region.segment, ["P1"]) == {"P1": _OK}, "step: ok"
    _saved = _State(_out / "region" / "segment" / "P1")
    assert (_saved.mesh, _saved.labels) == ("abc", [3, 32]), "step: taken field and result saved"
    assert _State(_out / "region" / "P1").labels == [], "step: a step run alone leaves the parent alone"

    # step : held state - the same key keeps the held state, Clear makes the next one rebuilt over kept fields
    Region_State(mesh="abcdef").Save(_out / "region" / "P1")
    assert Run(_region.segment, ["P1"]) == {"P1": _OK}, "held: ok"
    assert _State(_out / "region" / "segment" / "P1").labels == [3, 32], "held: the parent is not read again"
    _region.Clear()
    _region.segment.Clear(keep=["labels"])
    _again = _region.segment.State("P1")
    assert (_again.mesh, _again.labels) == ("abcdef", [3, 32]), "held: input fetched again, kept field over it"
    assert Run(_region.segment, ["P1"]) == {"P1": _OK}, "held: ok after clear"
    assert _State(_out / "region" / "segment" / "P1").labels == [6, 32], "held: worked on the fetched input"
    with pytest.raises(KeyError):
        _region.segment.Clear(keep=["ghost"])

    # step : the parent - steps in order on the parent state, a done step's state overwrites the parent's
    Region_State(mesh="abcd").Save(_out / "region" / "P2")
    assert Run(_region, ["P2"]) == {"P2": _OK}, "parent: ok"
    assert _State(_out / "region" / "P2").labels == [4, 32], "parent: step result written into the parent state"
    assert not (_out / "region" / "segment" / "P2").exists(), "parent: only the run job is saved"

    # step : save flag - a failed key and a run without save write nothing
    _half = Half("half", tmp_path, save_root=str(_out), log=None)
    assert Run(_half, ["h"])["h"] == Result(Custom_Code.CUSTOM, "changed then failed"), "save: failed"
    assert _State(_out / "half" / "h").labels == [], "save: failed key not saved"
    Region_State(mesh="ab").Save(_out / "region" / "P3")
    assert Run(_region.segment, ["P3"], save=False) == {"P3": _OK}, "save: ok without save"
    assert _State(_out / "region" / "segment" / "P3").labels == [], "save: nothing written without save"

    # step : run the top - no order is a warning and no step; own record under the top workspace
    assert Run(_top, ["all"]) == {"all": _OK}, "top: ok"
    _events = [json.loads(_l) for _l in (tmp_path / LOG_DIR / "events.jsonl").read_text().splitlines()]
    _own = [_e for _e in _events if _e["name"] == "job"]
    assert any(_e["message"] == "key ended" for _e in _own), "top: own record"
    assert any(_e["message"] == "no order - steps not run" for _e in _own), "top: warning without order"
    assert not (_out / "train" / "all").exists(), "top: no step run without order"

    # step : end states - returned Result, Job_Error from deep, any other error is FAILED, a step's is the parent's
    _coded = _top.group.coded
    caplog.clear()
    caplog.set_level(logging.INFO, logger="job")   # `Detach` 가 level 을 되돌림 - 셀 때마다
    _results = Run(_coded, ["ok", "bad", "warn", "boom"])
    assert _Counts(caplog.records, _coded.log.name) == [(1, 4), (2, 4), (3, 4), (4, 4)], "end: progress on key lines"
    assert _results["ok"] == _OK, "end: ok"
    assert _results["bad"] == Result(Custom_Code.CUSTOM, "custom failure"), "end: own code by Job_Error"
    assert _results["warn"] == Result(Custom_Code.CUSTOM, "returned failure"), "end: returned state"
    assert _results["boom"].code == Code.FAILED, "end: other error is FAILED"
    assert "ValueError: boom" in _results["boom"].reason, "end: error in the reason"
    _top.group.ORDER = ("coded",)   # meta 로만 엮은 묶음 - 선언할 클래스가 없음
    assert Run(_top.group, ["bad"])["bad"].code == Custom_Code.CUSTOM, "end: a step failure is the parent's"
    assert Run(_top.group, ["warn"])["warn"] == Result(Custom_Code.CUSTOM, "group/coded: returned failure"), \
        "end: a returned step failure names the step"

    # step : lock - the same (job, key) held elsewhere is LOCKED
    with File_Lock(_out / "group" / "coded" / "ok" / LOCK_FILE):
        assert Run(_coded, ["ok"])["ok"].code == Run_Code.LOCKED, "lock: held key"

    # step : stop - a set signal runs no key, a run without one is not stopped
    _signal = Stop_signal()
    _signal.set()
    assert Run(_top.group, ["ok"], stop=_signal) == {}, "stop: no key run"
    assert Run(_top.group, ["ok"])["ok"] == _OK, "stop: a run without the signal"

    # step : default key - one key of time and config hash
    assert re.fullmatch(r"\d{8}_\d{6}_[0-9a-f]{8}", next(iter(Run(_coded)))), "keys: default key"

    # step : workers - keys split to worker processes rebuilt from the same meta, state written by each
    for _k in ("a", "b"):
        Region_State(mesh="xy").Save(_out / "region" / _k)
    caplog.clear()
    caplog.set_level(logging.INFO, logger="job")
    _results = Run(_region.segment, ["a", "b"], workers=2)
    assert _results == {"a": _OK, "b": _OK}, f"workers: ok {_results}"
    assert _Counts(caplog.records, _region.segment.log.name) == [(1, 2), (2, 2)], "workers: progress counted here"
    assert _State(_out / "region" / "segment" / "b").labels == [2, 32], "workers: same tree and function configs"

    # step : isolate - one key in a worker process, the caller is not the one that worked
    _writer = Pid_Write("pid_write", tmp_path, save_root=str(_out), log=None)
    assert Run(_writer, ["p"], isolate=True) == {"p": _OK}, "isolate: ok"
    assert int((_out / "pid_write" / "p.pid").read_text()) != os.getpid(), "isolate: worked in another process"

    # step : stop into a step - the same signal reaches the step's Work, the parent ends stopped
    _chain = Job("chain", tmp_path, save_root=str(_out), log=None)
    _chain.Add_step("waiter", Stop_Wait("chain/waiter", tmp_path, save_root=str(_out), log=None))
    _chain.ORDER = ("waiter",)
    _got = _Stop_while_working(
        lambda s: Run(_chain, ["k"], stop=s), _out / "chain" / "waiter", ["k"], "stop step")
    _stopped = Result(Run_Code.STOPPED, Run_Code.STOPPED.name)
    assert _got == {"k": _stopped}, f"stop step: {_got}"

    # step : stop with workers - running workers stop, a key not started is left out
    _waiter = Stop_Wait("stop_wait", tmp_path, save_root=str(_out), log=None)
    _got = _Stop_while_working(
        lambda s: Run(_waiter, ["a", "b", "c"], workers=2, stop=s), _out / "stop_wait", ["a", "b"], "stop workers")
    assert _got == {"a": _stopped, "b": _stopped}, f"stop workers: running keys stopped, pending left out {_got}"
    assert not (_out / "stop_wait" / "c.pid").exists(), "stop workers: pending key not worked"

    # step : CLI - named top steps, exit code is the number of not-ok key results
    assert Main([_file, "train", "steps.train.meta.tag=cli"]) == 0, "cli: ok"
    with pytest.raises(ValueError):
        Main([])

    # step : broken - no source, empty or missing workspace, an unknown leaf name
    with pytest.raises(ValueError):
        Build()
    with pytest.raises(ValueError):
        Build(meta={"steps": {}})
    with pytest.raises(FileNotFoundError):
        Build(meta={"workspace": str(tmp_path / "nowhere")})
    with pytest.raises(KeyError):
        Build(_file, ["steps.ghost.epochs=1"])

    Detach("job")
