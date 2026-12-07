"""launcher test 의 job 과 기능 설정 - job 프로세스(spawn)가 다시 import 하는 자리라 test 파일 밖.

작업 구성 설정 하나를 `CONFIGS` 에 등록 - `test_job`(`Job_Config` + `epochs`, 0 이하 거부). 작업 다섯이 같이 씀.
기능 설정 둘을 `CONFIGS` 에 등록 - `test_model`(`patch`, `depth`), `test_loop`(`max_iters`).
job 아홉을 `JOBS` 에 등록 - 이름은 launcher meta 의 작업 이름.
- `unbuilt` : 생성자가 `FileNotFoundError` - job 프로세스 안 짓기 실패
- `train` : 작업 구성 설정 `epochs`, 기능 설정 `model.patch`, 단순한 값 `tag`(없으면 빈 글)를 자기 `save_root` 의 `done.txt` 에 씀
- `fail` : ERROR 기록 하나 - 실패 코드
- `crash` : 결과 없이 프로세스가 끝남 - 종료 코드 5
- `killed` : 자기 프로세스에 SIGKILL - 신호로 끊김
- `wait` : 멈춤 요청이 올 때까지 기다림, `LIMIT` 초 지나면 정상 종료 - 멈추면 멈춤 코드
- `pid_wait` : `save_root` 의 `pid.txt` 에 자기 pid 를 쓰고 `wait` 처럼 기다림 - 부모를 따라 끝나는지 볼 때
- `keyed` : 키 반복. `Keys()` 는 `a`, `b`, `bad`. 키마다 `save_root/<키>.txt` 에 `<pid> <스레드 상한> <tag>`, `bad` 는 실패.
  `Prepare` 는 `prepared.txt`, `Finish` 는 `failed.txt` 에 실패한 키. `Init_worker` 는 스레드 상한을 환경 변수 `KEYED_THREADS` 에
- `keyed_wait` : 키 반복. 키마다 `save_root/<키>.pid` 에 자기 pid 를 쓰고 `LIMIT` 초 잠 - 워커가 부모를 따라 끝나는지 볼 때
"""
from __future__ import annotations

import os
import signal
import time
from dataclasses import dataclass

from python_toolbox.config import CONFIGS, Base_Config
from python_toolbox.run.job import JOBS, Job, Job_Config
from python_toolbox.run.key_job import Done, Key_Job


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


@JOBS.Register_module("unbuilt")
class Unbuilt_Job(Job):
    def __init__(self, name: str, workspace: str, **kwarg) -> None:
        super().__init__(name, workspace, **kwarg)
        raise FileNotFoundError("input not found")


@JOBS.Register_module("pid_wait")
class Pid_Wait_Job(Wait_Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        (self.save_root / "pid.txt").write_text(str(os.getpid()))
        super().Work(**kw_function_configs)


@JOBS.Register_module("keyed")
class Keyed_Job(Key_Job):
    def Keys(self, **kw_function_configs: Base_Config) -> list[str]:
        return ["a", "b", "bad"]

    def Prepare(self, **kw_function_configs: Base_Config) -> None:
        (self.save_root / "prepared.txt").write_text("1")

    def Work(self, key: str, **kw_function_configs: Base_Config) -> Done:
        if key == "bad":
            raise ValueError("bad key")
        _text = f"{os.getpid()} {os.environ.get('KEYED_THREADS', '-')} {kw_function_configs.get('tag', '')}"
        (self.save_root / f"{key}.txt").write_text(_text)
        return Done(values={"key": key})

    def Finish(self, **kw_function_configs: Base_Config) -> None:
        (self.save_root / "failed.txt").write_text(" ".join(self.failed_keys))

    @classmethod
    def Init_worker(cls, threads: int) -> None:
        os.environ["KEYED_THREADS"] = str(threads)


@JOBS.Register_module("keyed_wait")
class Keyed_Wait_Job(Key_Job):
    #: 키 하나의 잠(초) - 끊기지 않으면 끝나서 test 가 실패로 봄.
    LIMIT = 10.0

    def Work(self, key: str, **kw_function_configs: Base_Config) -> Done:
        (self.save_root / f"{key}.pid").write_text(str(os.getpid()))
        time.sleep(self.LIMIT)
        return Done()
