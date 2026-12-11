"""job 의 선언 `Job` - 설정, 하위 job, state, 잎 job 의 `Work`. 돌리는 것은 `flow`.

이름은 트리 경로(`region/segment`) - logger 는 `job.region.segment`.
자리 `<workspace>/<경로>`, 저장 위치 `<save_root>/<경로>`.
키 하나의 state 폴더는 `<저장 위치>/<키>/` - state 의 `Save`, `Load`.
"""
from __future__ import annotations

import copy
import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, get_type_hints

from .. import clock
from ..config import Config
from ..constant import Result
from ..output.log import EVENT_FILE, LOG_FILE, Log_Config, Log_Output
from ..registry import Registry
from ..schema import Data_Schema


@dataclass
class Job_Config(Config):
    """job 설정의 부모 - 사용처가 상속해 field 를 더하고 `CONFIGS` 에 등록.

    Attributes:
        log: 기록 선언 - job 자리의 기록 폴더. `null` 이면 위 선언을 따름.
            기본은 `INFO` - stderr text, `LOG_FILE` text, `EVENT_FILE` JSON.
        workspace: 바탕 경로 - 있어야 함.
        save_root: 저장 바탕.
    """

    log: Log_Config | None = field(default_factory=lambda: Log_Config(
        level="INFO",
        output=[
            Log_Output(format="text", to="stderr"),
            Log_Output(format="text", to=LOG_FILE),
            Log_Output(format="json", to=EVENT_FILE)]
    ))
    workspace: str = ""
    save_root: str = ""

    __exclude_identity__: ClassVar[set[str]] = {"log"}


class Job:
    """job 하나. 잎 job 은 `Work` 를 구현, 하위 job 이 있는 job 은 하위 job 을 annotation 멤버로 선언.

    Attributes:
        name: 트리 경로.
        config: job 설정.
        functions: 기능 설정 - 실행 값과 합쳐 `Work` 에.
        steps: 하위 job - 차례대로 돎.
        owner: 부모 job. 맨 위면 None.
        workspace: job 자리.
        save_root: 저장 위치 - 키 state 폴더가 그 아래.
        log: job 의 logger.
    """

    #: 키마다의 state - 사용처의 `Data_Schema`. None 이면 state 없음.
    STATE: ClassVar[type[Data_Schema] | None] = None
    #: 부모 state 에서 입력으로 가져가는 field - 값을 복사해 자기 state 로.
    READS: ClassVar[tuple[str, ...]] = ()
    #: 설정 클래스 - `config_type` 이 없을 때. 있으면 `CONFIGS` 에서 이것의 하위.
    CONFIG: ClassVar[type[Job_Config]] = Job_Config

    def __init__(self, name: str, workspace: str | Path, **kwarg: Any) -> None:
        """설정을 짓고, 자리를 정하고, 선언한 하위 job 을 지음.

        하위 job 은 이름 `<이름>/<멤버>`, 같은 바탕, 기록 선언 없음(부모를 따름).

        Raises:
            ValueError: `save_root` 가 빔.
            KeyError, TypeError: 설정 짓기 그대로.
            FileNotFoundError: 바탕 경로 없음.
        """
        self.config = self.CONFIG.From_dict({**kwarg, "workspace": str(workspace)}, name)
        if not Path(workspace).is_dir():
            raise FileNotFoundError(f"{workspace}: job base path not found")
        if not self.config.save_root:
            raise ValueError(f"{name}: save_root is empty")
        self.name = name
        self.owner: Job | None = None
        self.functions: dict[str, Any] = {}
        self.steps: list[Job] = []
        self.workspace = Path(self.config.workspace) / name
        self.save_root = Path(self.config.save_root) / name
        self.log = logging.getLogger(f"job.{name.replace('/', '.')}" if name else "job")
        self._stop = threading.Event()
        for _member, _kind in get_type_hints(type(self)).items():
            if isinstance(_kind, type) and issubclass(_kind, Job):
                _path = f"{name}/{_member}" if name else _member
                _step = _kind(_path, workspace, save_root=self.config.save_root, log=None)
                self.Add_step(_member, _step)

    def Add_step(self, member: str, step: Job) -> None:
        """하위 job 을 멤버로 붙임 - 같은 멤버가 있으면 그 자리에서 바꿈, 없으면 끝에."""
        step.owner = self
        _old = getattr(self, member, None)
        if isinstance(_old, Job) and _old in self.steps:
            self.steps[self.steps.index(_old)] = step
        else:
            self.steps.append(step)
        setattr(self, member, step)

    def Work(
        self, key: str, state: Data_Schema | None, parent: Data_Schema | None, **values: Any
    ) -> Result:
        """잎 job 의 일 - state 를 고치고 종료 상태 `Result` 를 돌려줌.

        깊은 곳에서 그 코드로 끝낼 때는 `flow.Job_Error`, 멈춤은 `flow.Key_Stopped`.

        Args:
            key: 키.
            state: 이 job 의 state - `STATE` 가 없으면 None.
            parent: 부모의 state - 읽기만.
            **values: 기능 설정과 실행 값.
        """
        raise NotImplementedError(f"{type(self).__name__}.Work")

    def Keys(self, **values: Any) -> list[str]:
        """키를 안 줬을 때 대상 - 기본은 실행 하나의 키(시각 + 설정 hash). 대상을 고르는 job 이 override."""
        return [f"{clock.To_text(fmt='%Y%m%d_%H%M%S')}_{self.config.Hash()[:8]}"]

    def Take(
        self, key: str, parent: Data_Schema | None
    ) -> tuple[Data_Schema | None, dict[str, str]]:
        """키의 `(state, 폴더에 있던 field hash)`.

        기본값으로 짓고 폴더에 있는 것으로 채움. 부모가 있으면 `READS` field 를 가져옴 - 가져온 field 는 바뀐 것으로 셈.
        """
        if self.STATE is None:
            return None, {}
        _state = self.STATE()
        _state.Load(self.save_root / key)
        _before = _state.Field_hashes()
        for _name in self.READS if parent is not None else ():
            setattr(_state, _name, copy.deepcopy(getattr(parent, _name)))
        return _state, _before

    def stop(self) -> None:
        """멈춤 요청 - 키 사이, 하위 job 사이, `Work` 가 `stopped` 를 보고 끝냄. 하위 job 도 따름."""
        self._stop.set()

    def Clear_stop(self) -> None:
        """멈춤 요청을 지움 - 이 job 의 실행이 끝날 때."""
        self._stop.clear()

    @property
    def stopped(self) -> bool:
        """멈춤 요청이 왔나 - 자기 또는 위 job."""
        return self._stop.is_set() or (self.owner is not None and self.owner.stopped)


#: job 클래스 등록표 - 이름은 meta 트리의 job 이름(경로의 끝).
JOBS = Registry[type[Job]]("job", Job)
