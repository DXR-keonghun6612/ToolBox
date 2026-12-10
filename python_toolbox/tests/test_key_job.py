"""Key_Job - `Run(keys, workers, **기능 설정)` 이 `Prepare` -> 키 고르기 -> 키마다 `Work` -> `Finish` 를 `Job.Run` 의 앞뒤 안에서 돌림.

입력 파일 없음. job 클래스는 `tests/support/_jobs.py` 의 `keyed` - 워커 프로세스(spawn)가 다시 import 함.
멈춤, 대상 없음은 이 파일의 job - 워커 없이 돎. 케이스마다 빈 폴더(`tmp_path`), 기록은 pytest 의 `caplog`.
"""
from __future__ import annotations

import logging
import os
from typing import Any

import pytest
from support._jobs import Keyed_Job

from python_toolbox.constant import Code
from python_toolbox.run.job import Run_Code
from python_toolbox.run.key_job import Done, Key_Code, Key_Job, Key_Stopped


class _Stops_first(Key_Job):
    def Keys(self, **kw_function_configs: Any) -> list[str]:
        return ["a", "b"]

    def Work(self, key: str, **kw_function_configs: Any) -> Done:
        self.stop()
        return Done()


class _Stops_inside(Key_Job):
    def Work(self, key: str, **kw_function_configs: Any) -> Done:
        raise Key_Stopped("stopped before writing")


class _Finish_breaks(Key_Job):
    def Work(self, key: str, **kw_function_configs: Any) -> Done:
        return Done()

    def Finish(self, **kw_function_configs: Any) -> None:
        raise OSError("cannot write")


class _No_choice(Key_Job):
    def Work(self, key: str, **kw_function_configs: Any) -> Done:
        return Done()


def _Keyed(tmp_path, name: str) -> Keyed_Job:
    _job = Keyed_Job(name, tmp_path, save_root=str(tmp_path), log=None)
    _job.save_root.mkdir()
    return _job


def _Messages(caplog, message: str) -> list[logging.LogRecord]:
    return [_r for _r in caplog.records if _r.getMessage() == message]


def test_key_job_flow(tmp_path, caplog):
    caplog.set_level(logging.INFO)

    # step : no keys given - the job's own choice, one failing key does not stop the rest, finish sees it
    _job = _Keyed(tmp_path, "all")
    _code, _content = _job.Run(tag="t")["all"]
    assert _code == Key_Code.KEY_FAILED and _content.startswith("KEY_FAILED") and _job.failed_keys == ["bad"], \
        "all: failing key - key failed code"
    assert (_job.save_root / "prepared.txt").is_file(), "all: prepare ran"
    assert (_job.save_root / "failed.txt").read_text() == "bad", "all: finish saw the failed key"
    assert (_job.save_root / "a.txt").read_text() == f"{os.getpid()} - t", "all: in this process, function config reached"
    assert (_job.save_root / "b.txt").is_file(), "all: key after the failure ran"
    assert [_r.key for _r in _Messages(caplog, "key done")] == ["a", "b"], "all: done records"
    _failed = _Messages(caplog, "key failed")
    assert [_r.key for _r in _failed] == ["bad"] and "bad key" in _failed[0].reason and _failed[0].trace, \
        "all: failed record with reason and trace"
    assert _Messages(caplog, "keys chosen")[-1].count == 3, "all: chosen count"

    # step : keys given - only those, ok
    caplog.clear()
    _job = _Keyed(tmp_path, "given")
    assert _job.Run(keys=["b"])["given"][0] == Code.OK, "given: ok"
    assert not (_job.save_root / "a.txt").exists() and (_job.save_root / "b.txt").is_file(), "given: only the given key"

    # step : workers - keys in worker processes built again, Init_worker per worker, results recorded by the parent
    caplog.clear()
    _job = _Keyed(tmp_path, "pool")
    assert _job.Run(keys=["a", "b"], workers=2, tag="w")["pool"][0] == Code.OK, "pool: ok"
    _threads = max(1, (os.cpu_count() or 1) // 2)
    for _key in ("a", "b"):
        _pid, _set, _tag = (_job.save_root / f"{_key}.txt").read_text().split()
        assert int(_pid) != os.getpid() and _set == str(_threads) and _tag == "w", \
            f"pool: {_key} in a worker with Init_worker"
    assert sorted(_r.key for _r in _Messages(caplog, "key done")) == ["a", "b"], "pool: done records in the parent"

    # step : run args checked before the work
    _checked = _Keyed(tmp_path, "checked")
    for _kwarg, _error in [({"keys": "a"}, TypeError), ({"keys": [1]}, TypeError), ({"workers": "2"}, TypeError),
                           ({"workers": True}, TypeError), ({"workers": 0}, ValueError)]:
        with pytest.raises(_error):
            _checked.Run(**_kwarg)
    assert not (_checked.save_root / "prepared.txt").exists(), "checked: nothing ran"

    # step : stop between keys - the rest not run, stopped code
    caplog.clear()
    _stop = _Stops_first("stop", tmp_path, save_root=str(tmp_path), log=None)
    assert _stop.Run()["stop"][0] == Run_Code.STOPPED, "stop: stopped code"
    assert [_r.key for _r in _Messages(caplog, "key done")] == ["a"], "stop: second key not run"

    # step : stop inside a key - not a failure
    caplog.clear()
    _inside = _Stops_inside("inside", tmp_path, save_root=str(tmp_path), log=None)
    assert _inside.Run(keys=["a"])["inside"][0] == Code.OK and _inside.failed_keys == [], "inside: not failed"
    assert [_r.key for _r in _Messages(caplog, "key stopped")] == ["a"], "inside: stopped record"

    # step : finish fails after the keys - its own code
    _finish = _Finish_breaks("finish", tmp_path, save_root=str(tmp_path), log=None)
    assert _finish.Run(keys=["a"])["finish"][0] == Key_Code.FINISH_FAILED, "finish: finish failed code"

    # step : no keys given to a job that does not choose - fails
    _none = _No_choice("none", tmp_path, save_root=str(tmp_path), log=None)
    assert _none.Run()["none"][0] == Code.FAILED, "none: no keys fails"
    assert _none.Run(keys=["a"])["none"][0] == Code.OK, "none: given keys ok"
