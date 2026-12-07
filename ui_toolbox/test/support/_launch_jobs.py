"""`Main.launch` test 의 job - job 프로세스(spawn)가 다시 import 하는 자리라 test 파일 밖.

작업 구성 설정 `ui_test_job` 하나를 `CONFIGS` 에 등록 - 칸을 더하지 않은 `Job_Config` 하위. job 셋이 같이 씀.
job 넷을 python_toolbox `JOBS` 에 등록 - 이름은 launcher meta 의 작업 이름. 기능 설정은 없음.
- `quick` : 바로 끝남 - 정상 종료
- `broken` : ERROR 기록 하나 - 실패
- `wait` : 멈춤 요청이 올 때까지 기다림, `LIMIT` 초 지나면 정상 종료 - 멈추면 멈춤 코드
- `keyed` : 키 반복 - 받은 키마다 `keyed work <키>` 한 줄. 대상을 스스로 안 고름
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from python_toolbox.config import CONFIGS, Base_Config
from python_toolbox.run.job import JOBS, Job, Job_Config
from python_toolbox.run.key_job import Done, Key_Job


@CONFIGS.Register_module("ui_test_job")
@dataclass
class Ui_Test_Job_Config(Job_Config):
    pass


@JOBS.Register_module("quick")
class Quick_Job(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        self.log.info("quick work")


@JOBS.Register_module("broken")
class Broken_Job(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        self.log.error("broken")


@JOBS.Register_module("wait")
class Wait_Job(Job):
    #: 멈춤 요청이 안 오면 스스로 끝낼 때까지(초).
    LIMIT = 10.0

    def Work(self, **kw_function_configs: Base_Config) -> None:
        _until = time.monotonic() + self.LIMIT
        while not self.stopped and time.monotonic() < _until:
            time.sleep(0.05)


@JOBS.Register_module("keyed")
class Keyed_Job(Key_Job):
    def Work(self, key: str, **kw_function_configs: Base_Config) -> Done:
        self.log.info(f"keyed work {key}")
        return Done()
