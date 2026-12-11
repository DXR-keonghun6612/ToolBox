"""실행 환경 차이 - 이 OS 판별, 프로세스 사이 파일 잠금(쥔 동안 다른 프로세스는 못 걸고, 풀면 걸림).

입력 파일 없음. 잠금을 쥐는 자식은 `tests/support/_process.py` 의 `Hold_lock` - spawn 자식이 다시 import 함.
케이스마다 빈 폴더(`tmp_path`) - 잠금 파일과 자식의 신호 파일을 그 아래에 둠.
"""
from __future__ import annotations

import multiprocessing
import platform
import time
from pathlib import Path

import pytest
from support._process import Hold_lock

from python_toolbox.flow import START_METHOD
from python_toolbox.system import File_Lock, Operating_System


def test_system(tmp_path: Path) -> None:
    # step : this OS - the name platform reports, other names do not match
    assert Operating_System.Matches_os(platform.system().lower()), "os: this OS matches"
    assert not Operating_System.Matches_os("window"), "os: a near name does not match"

    # step : lock in this process - taken and released, the lock file stays
    _lock = tmp_path / "lock"
    with File_Lock(_lock):
        pass
    assert _lock.is_file(), "lock: file kept after release"

    # step : another process holds it - no-wait fails at once
    _child = multiprocessing.get_context(START_METHOD).Process(target=Hold_lock, args=(str(tmp_path),))
    _child.start()
    try:
        _until = time.monotonic() + 30.0
        while not (tmp_path / "held").exists():
            assert _child.is_alive(), "held: child ended before taking the lock"
            assert time.monotonic() < _until, "held: child did not take the lock in time"
            time.sleep(0.05)
        with pytest.raises(BlockingIOError):
            with File_Lock(_lock, wait=False):
                pass

        # step : released by the other process - waiting lock is taken
        (tmp_path / "release").write_text("1")
        with File_Lock(_lock):
            pass
    finally:
        _child.join(10)
        if _child.is_alive():
            _child.kill()
    assert _child.exitcode == 0, f"child: exit code {_child.exitcode}"
