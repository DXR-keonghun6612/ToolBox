"""process test 의 프로세스 대상 - spawn 자식이 다시 import 하는 자리라 test 파일 밖.

셋 모두 test 가 띄우는 가운데 프로세스(host) - test 가 host 를 끊고, 그 아래 자식이 따라 끝나는지 봄.
- `Host_child` : `Follow_parent` 를 건 자식 하나를 띄우고 기다림. 자식은 `<폴더>/child.pid` 에 자기 pid
- `Host_launcher` : launcher 로 `pid_wait` 하나를 돌림 - job 은 `<폴더>/out/pid_wait/pid.txt` 에 자기 pid
- `Host_key_job` : `keyed_wait` 를 키 둘, 워커 둘로 돌림 - 워커는 `<폴더>/out/keyed_wait/<키>.pid` 에 자기 pid

`Hold_lock` 은 system test 의 자식 - 잠금을 쥐고 `<폴더>/held` 를 쓴 뒤 `<폴더>/release` 가 생길 때까지 쥠.
"""
from __future__ import annotations

import multiprocessing
import os
import time
from pathlib import Path

from support import _jobs  # noqa: F401 - 등록(`JOBS`, `CONFIGS`)

from python_toolbox.run.launcher import Launcher
from python_toolbox.run.process import START_METHOD, Follow_parent
from python_toolbox.system import File_Lock

#: host 가 스스로 끝낼 때까지(초) - 끊기지 않으면 끝나서 test 가 실패로 봄.
LIMIT = 10.0


def _Child(folder: str) -> None:
    Follow_parent()
    (Path(folder) / "child.pid").write_text(str(os.getpid()))
    time.sleep(LIMIT)


def Host_child(folder: str) -> None:
    _child = multiprocessing.get_context(START_METHOD).Process(target=_Child, args=(folder,))
    _child.start()
    _child.join()


def Host_launcher(folder: str) -> None:
    _meta = {"workspace": folder, "save_path": "out", "log": None, "meta": {"pid_wait": {"config_type": "test_job"}}}
    Launcher(meta=_meta).Run(["pid_wait"])


def Host_key_job(folder: str) -> None:
    _jobs.Keyed_Wait_Job("keyed_wait", folder, save_root=f"{folder}/out").Run(keys=["a", "b"], workers=2)


def Hold_lock(folder: str) -> None:
    with File_Lock(Path(folder) / "lock"):
        (Path(folder) / "held").write_text("1")
        _until = time.monotonic() + LIMIT
        while not (Path(folder) / "release").exists() and time.monotonic() < _until:
            time.sleep(0.05)
