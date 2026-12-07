"""launcher test 의 job 과 기능 설정 - job 프로세스(spawn)가 다시 import 하는 자리라 test 파일 밖.

작업 구성 설정 하나를 `CONFIGS` 에 등록 - `test_job`(`Job_Config` + `epochs`, 0 이하 거부). 작업 다섯이 같이 씀.
기능 설정 둘을 `CONFIGS` 에 등록 - `test_model`(`patch`, `depth`), `test_loop`(`max_iters`).
job 다섯을 `JOBS` 에 등록 - 이름은 launcher meta 의 작업 이름.
- `train` : 작업 구성 설정 `epochs`, 기능 설정 `model.patch`, 단순한 값 `tag`(없으면 빈 글)를 자기 `save_root` 의 `done.txt` 에 씀
- `fail` : ERROR 기록 하나 - 실패 코드
- `crash` : 결과 없이 프로세스가 끝남 - 종료 코드 5
- `killed` : 자기 프로세스에 SIGKILL - 신호로 끊김
- `wait` : 멈춤 요청이 올 때까지 기다림, `LIMIT` 초 지나면 정상 종료 - 멈추면 멈춤 코드
"""
from __future__ import annotations

import os
import signal
import time
from dataclasses import dataclass

from python_toolbox.config import CONFIGS, Base_Config
from python_toolbox.run.job import JOBS, Job, Job_Config


@CONFIGS.Register_module("test_job")
@dataclass
class Test_Job_Config(Job_Config):
    epochs: int = 1

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.epochs > 0:
            raise ValueError("out of range ['epochs']")


@CONFIGS.Register_module("test_model")
@dataclass
class Model_Config(Base_Config):
    patch: int = 0
    depth: int = 0


@CONFIGS.Register_module("test_loop")
@dataclass
class Loop_Config(Base_Config):
    max_iters: int = 0


@JOBS.Register_module("train")
class Train_Job(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        _text = f"{self.config.epochs} {kw_function_configs['model'].patch} {kw_function_configs.get('tag', '')}"
        (self.save_root / "done.txt").write_text(_text)


@JOBS.Register_module("fail")
class Fail_Job(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        self.log.error("broken")


@JOBS.Register_module("crash")
class Crash_Job(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        os._exit(5)


@JOBS.Register_module("killed")
class Killed_Job(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        os.kill(os.getpid(), signal.SIGKILL)


@JOBS.Register_module("wait")
class Wait_Job(Job):
    #: 멈춤 요청이 안 오면 스스로 끝낼 때까지(초) - 정상 종료로 끝나 test 가 실패로 봄.
    LIMIT = 10.0

    def Work(self, **kw_function_configs: Base_Config) -> None:
        _until = time.monotonic() + self.LIMIT
        while not self.stopped and time.monotonic() < _until:
            time.sleep(0.05)
