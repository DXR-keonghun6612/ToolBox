"""Follow_parent - 부모가 사라지면 자식이 따라 끝남. 사슬로 아래까지 - 직접 띄운 자식, launcher 의 job 프로세스, 키 반복의 워커.

입력 파일 없음. 프로세스 대상은 `tests/support/_process.py` - spawn 자식이 다시 import 함.
케이스마다 빈 폴더(`tmp_path`) - 자식이 자기 pid 를 그 아래에 씀. test 가 가운데 프로세스(host)를 SIGKILL 로 끊음.
"""
from __future__ import annotations

import multiprocessing
import os
import signal
import time
from pathlib import Path

import pytest
from support._process import Host_child, Host_key_job, Host_launcher

from python_toolbox.run.process import START_METHOD, Follow_parent

#: 자식이 따라 끝나기를 기다리는 시간(초) - host 의 `LIMIT` 보다 짧아야 따라 끝난 것으로 셈.
WAIT = 5.0


def _Wait_file(path: Path, seconds: float = 30.0) -> int:
    """`path` 가 생길 때까지 기다려 그 안의 pid."""
    _until = time.monotonic() + seconds
    while not (path.is_file() and path.read_text()):
        if time.monotonic() > _until:
            raise AssertionError(f"wait: {path.name} not written in time")
        time.sleep(0.05)
    return int(path.read_text())


def _Alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _Gone_after_kill(host, folder: Path, pid_files: list[str]) -> None:
    """`folder` 에서 host 를 띄우고 자식 pid 를 받은 뒤 host 를 끊음. 자식이 `WAIT` 안에 모두 끝나야 함."""
    folder.mkdir()
    _proc = multiprocessing.get_context(START_METHOD).Process(target=host, args=(str(folder),))
    _proc.start()
    pid_files = [folder / _f for _f in pid_files]
    _pids = [_Wait_file(_f) for _f in pid_files]
    os.kill(_proc.pid, signal.SIGKILL)
    _proc.join()
    _until = time.monotonic() + WAIT
    while any(_Alive(_p) for _p in _pids):
        if time.monotonic() > _until:
            for _p in _pids:
                if _Alive(_p):
                    os.kill(_p, signal.SIGKILL)
            raise AssertionError(f"{host.__name__}: children outlived the host")
        time.sleep(0.05)


def test_process_flow(tmp_path):
    # step : not a multiprocessing child - nothing to follow
    with pytest.raises(RuntimeError):
        Follow_parent()

    # step : a direct child ends when its parent is killed
    _Gone_after_kill(Host_child, tmp_path / "direct", ["child.pid"])

    # step : a launcher's job process ends when the launcher process is killed
    _Gone_after_kill(Host_launcher, tmp_path / "launched", ["out/pid_wait/pid.txt"])

    # step : key job workers end when the job process is killed
    _Gone_after_kill(Host_key_job, tmp_path / "keyed", ["out/keyed_wait/a.pid", "out/keyed_wait/b.pid"])
