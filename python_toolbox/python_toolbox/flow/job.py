"""job 의 선언 `Job` - 설정, 하위 job, state, `Work`. 돌리는 것은 `flow`.

이름은 트리 경로(`region/segment`) - logger 는 `job.region.segment`.
자리 `<workspace>/<경로>`, 저장 위치 `<save_root>/<경로>`.
키 하나의 state 폴더는 `<저장 위치>/<키>/` - state 의 `Save`, `Load`.
job 은 state 하나와 그 키를 쥠 - 같은 키면 그대로, 다른 키면 새로 지음. 부모 state 요청은 재귀.
기본 `Work` 는 차례 목록(`ORDER`)의 하위 job 을 돌림 - 지금 state 의 값을 그대로 넘기고, 성공하면 같은 이름 field 를 받아 덮음.
"""
from __future__ import annotations

import copy
import logging
from collections.abc import Iterable
from dataclasses import dataclass, field, fields
from multiprocessing.synchronize import Event
from pathlib import Path
from typing import Any, ClassVar, get_type_hints

from .. import clock
from ..config import Config
from ..constant import Code, Result
from ..output.log import EVENT_FILE, LOG_FILE, Log_Config, Log_Output
from ..registry import Registry
from ..schema import Data_Schema
from .error import Key_Stopped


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
        steps: 하위 job - 트리 구조. 도는 차례는 `ORDER`.
        owner: 부모 job. 맨 위면 None.
        workspace: job 자리.
        save_root: 저장 위치 - 키 state 폴더가 그 아래.
        log: job 의 logger.
    """

    #: 키마다의 state - 사용처의 `Data_Schema`. None 이면 state 없음.
    STATE: ClassVar[type[Data_Schema] | None] = None
    #: 부모 state 에서 입력으로 가져가는 field - 값을 복사해 자기 state 로.
    INPUTS: ClassVar[tuple[str, ...]] = ()
    #: 기본 `Work` 가 도는 하위 job 멤버 이름 - 차례대로. 위에서 자동으로 돌릴 때만 선언.
    ORDER: ClassVar[tuple[str, ...]] = ()
    #: 설정 클래스 - `config_type` 이 없을 때. 있으면 `CONFIGS` 에서 이것의 하위.
    CONFIG: ClassVar[type[Job_Config]] = Job_Config

    def __init__(self, name: str, workspace: str | Path, **kwarg: Any) -> None:
        """설정을 짓고, 자리를 정하고 저장 위치를 만들고, 선언한 하위 job 을 지음.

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
        self.save_root.mkdir(parents=True, exist_ok=True)
        self.log = logging.getLogger(f"job.{name.replace('/', '.')}" if name else "job")
        self._key: str | None = None
        self._state: Data_Schema | None = None
        self._saved: dict[str, str] = {}   # 저장 위치에 있던 field hash - `Save` 가 바뀐 것만 씀
        self._keep: dict[str, Any] = {}    # `Clear` 가 남긴 field - 다음에 지을 때 덮음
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
        self, key: str, state: Data_Schema | None, parent: Data_Schema | None, stop: Event,
        **values: Any,
    ) -> Result:
        """키 하나의 일 - state 를 고치고 종료 상태 `Result` 를 돌려줌. 잎 job 은 override.

        기본은 `ORDER` 의 하위 job 을 차례대로 - 하위 job 의 `INPUTS` 를 이 state 에서 그대로 채우고 그 job 의 `Work`,
        성공하면 같은 이름 field 를 이 state 에 덮음. 실패하면 그 종료 상태로 끝. `ORDER` 가 비면 경고하고 성공.
        깊은 곳에서 그 코드로 끝낼 때는 `flow.Job_Error`, 멈춤은 `flow.Key_Stopped`.

        Args:
            key: 키.
            state: 이 job 의 state - `STATE` 가 없으면 None.
            parent: 부모의 state - 읽기만. 없으면 None.
            stop: 실행의 멈춤 신호 - 서면 알맞은 자리에서 `flow.Key_Stopped`.
            **values: 기능 설정과 실행 값. 하위 job 에는 그 job 의 기능 설정과 합쳐 감.

        Raises:
            Key_Stopped: 하위 job 사이에 멈춤 요청.
            TypeError: 하위 job 의 `Work` 가 `Result` 가 아닌 것을 돌려줌.
        """
        if not self.ORDER:
            self.log.warning("no order - steps not run", extra={"key": key})
            return Result(Code.OK)
        _values = {_k: _v for _k, _v in values.items()
                   if _k not in self.functions or _v is not self.functions[_k]}   # 실행 값만 - 기능 설정은 job 마다
        for _member in self.ORDER:
            if stop.is_set():
                raise Key_Stopped()
            _step: Job = getattr(self, _member)
            _sub = _step.State(key)
            if _sub is not None and state is not None:
                for _name in _step.INPUTS:
                    setattr(_sub, _name, copy.deepcopy(getattr(state, _name)))
            _result = _step.Work(key, _sub, state, stop, **{**_step.functions, **_values})
            if not isinstance(_result, Result):
                raise TypeError(f"{type(_step).__name__}.Work must return a Result, got {type(_result).__name__}")
            if _result.code != Code.OK:
                return Result(_result.code, f"{_step.name}: {_result.reason}")
            if state is not None and _sub is not None:
                for _name in {_f.name for _f in fields(state)} & {_f.name for _f in fields(_sub)}:
                    setattr(state, _name, getattr(_sub, _name))
        return Result(Code.OK)

    def Keys(self, **values: Any) -> list[str]:
        """키를 안 줬을 때 대상 - 기본은 실행 하나의 키(시각 + 설정 hash). 대상을 고르는 job 이 override."""
        return [f"{clock.To_text(fmt='%Y%m%d_%H%M%S')}_{self.config.Hash()[:8]}"]

    def State(self, key: str) -> Data_Schema | None:
        """키의 state - 쥔 키와 같으면 그대로, 다르면 새로 지어 쥠. `STATE` 가 없으면 None.

        지을 때 - 기본값, 자기 저장 위치의 것, 부모가 있으면 부모 state(같은 길로 얻음)의 `INPUTS`, `Clear` 가 남긴 field 차례.
        부모에서 가져온 field 와 남긴 field 는 바뀐 것으로 셈.

        Raises:
            ValueError: `INPUTS` 가 있는데 부모 state 가 없음.
        """
        if self.STATE is None:
            return None
        if self._key == key and self._state is not None:
            return self._state
        _state = self.Make_state(key)
        self._saved = _state.Field_hashes()
        if self.INPUTS and self.owner is not None:
            _parent = self.owner.State(key)
            if _parent is None:
                raise ValueError(f"{self.name}: INPUTS {list(self.INPUTS)} but the parent has no state")
            for _name in self.INPUTS:
                setattr(_state, _name, copy.deepcopy(getattr(_parent, _name)))
        for _name, _value in self._keep.items():
            setattr(_state, _name, _value)
        self._key, self._state, self._keep = key, _state, {}
        return _state

    def Clear(self, keep: Iterable[str] = ()) -> None:
        """쥔 키를 지움 - 다음 `State` 가 새로 지음. `keep` field 는 지금 값을 그 위에 덮음.

        Raises:
            KeyError: state 에 없는 field 이름.
        """
        _keep = list(keep)
        if self._state is not None:
            _unknown = set(_keep) - {_f.name for _f in fields(self._state)}
            if _unknown:
                raise KeyError(f"{self.name}: no field {sorted(_unknown)}")
            self._keep = {_n: getattr(self._state, _n) for _n in _keep}
        self._key, self._state = None, None

    def Save(self) -> None:
        """쥔 state 의 바뀐 field 를 그 키의 state 폴더에 씀. 쥔 state 가 없으면 안 씀."""
        if self._key is None or self._state is None:
            return
        _now = self._state.Field_hashes()
        _changed = [_n for _n, _h in _now.items() if self._saved.get(_n) != _h]
        if _changed:
            self._state.Save(self.save_root / self._key, _changed)
        self._saved = _now

    def Make_state(self, key: str) -> Data_Schema:
        """키로 state 를 지음 - 기본값 위에 자기 저장 위치의 것. 다른 곳(정본 등)에서 짓는 job 이 override. `STATE` 가 있을 때만 불림."""
        assert self.STATE is not None
        _state = self.STATE()
        _state.Load(self.save_root / key)
        return _state


#: job 클래스 등록표 - 이름은 meta 트리의 job 이름(경로의 끝).
JOBS = Registry[type[Job]]("job", Job)
