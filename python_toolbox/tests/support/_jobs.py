"""flow test 의 job 과 설정 - 워커 프로세스(spawn)가 다시 import 하는 자리라 test 파일 밖.

설정 - `test_model`(`patch`, `depth`) 기능 설정, `test_job`(`Job_Config` + `epochs`, 0 이하 거부) job 설정.
state - `Region_State`(`mesh` 글, `labels` 번호 목록). 부모와 하위 job가 같이 씀.
job - `JOBS` 에 등록, 이름은 meta 트리의 job 이름.
- `segment` : `mesh` 를 부모에서 가져가(`INPUTS`) `labels` 를 `[len(mesh), 기능 설정 patch 또는 0]` 으로
- `region` : 하위 job `segment` 를 선언하고 차례 목록(`ORDER`)에 둠, state `Region_State`
- `half` : state `labels` 를 `[1]` 로 고치고 `Result(CUSTOM)` 을 돌려줌 - 실패한 키는 저장 안 됨을 볼 때
- `train` : `save_root/<키>/done.txt` 에 `<epochs> <model.patch> <tag>`
- `coded` : 키 `bad` 는 `Job_Error(CUSTOM)`, `boom` 은 예외, `warn` 은 `Result(CUSTOM)` 을 돌려줌, 나머지는 성공
- `pid_wait` : 키마다 `save_root/<키>.pid` 에 자기 pid, `LIMIT` 초 잠 - 워커가 부모를 따라 끝나는지 볼 때
- `pid_write` : 키마다 `save_root/<키>.pid` 에 자기 pid - 어느 프로세스에서 돌았는지 볼 때
- `stop_wait` : 키마다 `save_root/<키>.pid` 에 자기 pid, 멈춤 요청까지 기다려 `Key_Stopped`. `LIMIT` 초 지나면 성공
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any

from python_toolbox.config import CONFIGS, Config
from python_toolbox.constant import Code, Result
from python_toolbox.flow import Job_Error, Key_Stopped, Run_Code
from python_toolbox.flow.job import JOBS, Job, Job_Config
from python_toolbox.schema import Data_Schema


class Custom_Code(IntEnum):
    """사용처 결과 코드 - `Run_Code` 다음."""

    CUSTOM = max(Run_Code) + 1


@CONFIGS.Register("test_job")
@dataclass
class Test_Job_Config(Job_Config):
    epochs: int = 1

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.epochs > 0:
            raise ValueError("out of range ['epochs']")


@CONFIGS.Register("test_model")
@dataclass
class Model_Config(Config):
    patch: int = 0
    depth: int = 0


@dataclass
class Region_State(Data_Schema):
    mesh: str = ""
    labels: list[int] = field(default_factory=list)


@JOBS.Register("segment")
class Segment(Job):
    STATE = Region_State
    INPUTS = ("mesh",)

    def Work(self, key: str, state: Any, parent: Any, stop: Any, **values: Any) -> Result:
        _model = values.get("model")
        state.labels = [len(state.mesh), _model.patch if _model is not None else 0]
        return Result(Code.OK)


@JOBS.Register("region")
class Region(Job):
    STATE = Region_State
    ORDER = ("segment",)
    segment: Segment


@JOBS.Register("half")
class Half(Job):
    STATE = Region_State

    def Work(self, key: str, state: Any, parent: Any, stop: Any, **values: Any) -> Result:
        state.labels = [1]
        return Result(Custom_Code.CUSTOM, "changed then failed")


@JOBS.Register("train")
class Train(Job):
    CONFIG = Test_Job_Config

    def Work(self, key: str, state: Any, parent: Any, stop: Any, **values: Any) -> Result:
        _text = f"{self.config.epochs} {values['model'].patch} {values.get('tag', '')}"
        (self.save_root / key / "done.txt").write_text(_text)
        return Result(Code.OK)


@JOBS.Register("coded")
class Coded(Job):
    def Work(self, key: str, state: Any, parent: Any, stop: Any, **values: Any) -> Result:
        if key == "bad":
            raise Job_Error(Custom_Code.CUSTOM, "custom failure")
        if key == "boom":
            raise ValueError("boom")
        if key == "warn":
            return Result(Custom_Code.CUSTOM, "returned failure")
        return Result(Code.OK)


@JOBS.Register("pid_wait")
class Pid_Wait(Job):
    #: 키 하나의 잠(초) - 끊기지 않으면 끝나서 test 가 실패로 봄.
    LIMIT = 10.0

    def Work(self, key: str, state: Any, parent: Any, stop: Any, **values: Any) -> Result:
        (self.save_root / f"{key}.pid").write_text(str(os.getpid()))
        time.sleep(self.LIMIT)
        return Result(Code.OK)


@JOBS.Register("pid_write")
class Pid_Write(Job):
    def Work(self, key: str, state: Any, parent: Any, stop: Any, **values: Any) -> Result:
        (self.save_root / f"{key}.pid").write_text(str(os.getpid()))
        return Result(Code.OK)


@JOBS.Register("stop_wait")
class Stop_Wait(Job):
    #: 멈춤 요청이 안 오면 스스로 끝낼 때까지(초) - 끝나면 test 가 실패로 봄.
    LIMIT = 10.0

    def Work(self, key: str, state: Any, parent: Any, stop: Any, **values: Any) -> Result:
        (self.save_root / f"{key}.pid").write_text(str(os.getpid()))
        if stop.wait(self.LIMIT):
            raise Key_Stopped()
        return Result(Code.OK)
