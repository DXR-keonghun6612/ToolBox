"""작업의 바탕 - `(name, workspace, **칸)` 으로 지어지고, `Run(**기능 설정)` 이 기능 설정을 남긴 뒤 `Work` 를 돌림. 실패는 그 작업 logger 의 ERROR 기록으로 셈.

설정 두 겹 - 작업 구성 설정(`Job_Config`, 생성자)과 기능 설정(`Run` 의 인자). job 은 launcher 설정의 모양을 모름.
경로는 job 의 것 - `workspace` 는 도는 자리(기록), `save_root` 는 결과 저장 기본 위치. 생성자가 확인.
`Run` 이 결과 저장 경로를 만듦(`_Make_save_path`, 기본 `save_root`) - 사용처가 override 해 기능 설정으로 그 아래 자리를 정함.
`Run` 은 기능 설정을 그 경로에 남김 - 이미 있으면 정체성을 비교, 다르면 `Work` 없이 실패.
`Run` 의 결과는 `{이름: (코드, 기능 설정 Hash, 내용)}` - 정체성은 기능 설정으로만. 코드와 내용은 `Outcome` 이 정함.
진행, 결과, 실패는 모두 logging 으로 남김 - 따로 event 없음. 어느 프로세스에서 돌릴지는 부르는 쪽 몫.
키마다 반복, 워커 풀 같은 실행 방식은 안 가짐 - 기능 쪽.
멈춤은 요청만(`stop`) - `Work` 가 `stopped` 를 보고 끝냄.
job 클래스는 `JOBS` 에 등록 - 이름은 launcher meta 의 작업 이름.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from ..config import Base_Config
from ..file import Read_from, Write_to
from ..registry import Registry
from ..schema import Walk, Walk_rule
from .log import LOG_DIR, Attach, Begin_run, Default_log, Detach, Log_Config
from .unit import Diff, Hash_of, Unit_Config

#: `save_root` 에 남기는 기능 설정 파일 이름.
CONFIG_FILE = "config.yaml"
#: 정상 종료 코드.
OK = 0
#: 구분 없는 실패 - `Work` 의 예외, ERROR 기록, 결과 없이 끝난 job 프로세스.
FAILED = 1
#: 멈춤 요청으로 끝남.
STOPPED = 2
#: job 프로세스가 신호로 끊김 - launcher 가 남김.
KILLED = 3
#: 결과 코드 -> 이름. 0 밖은 1 이상 - 사용처 job 이 4 부터 더해 `Outcome` 에서 씀.
CODES: dict[int, str] = {FAILED: "Failed", STOPPED: "Stopped", KILLED: "Killed"}
#: job 결과 하나 - `(코드, 기능 설정 Hash, 내용)`.
Result = tuple[int, str, str]


@dataclass
class Job_Config(Unit_Config):
    """작업 구성 설정 - job 을 짓고 돌리는 값. 작업마다 상속 안 함 - 작업마다의 차이는 job 클래스와 기능 설정.

    Attributes:
        log: job 기록의 선언. 기본 `Default_log` - `workspace` 의 `LOG_DIR` 에 남음, 기록이 없으면 빈 줄. 끄려면 `null`.
        workspace: job 이 도는 자리 - 있어야 함.
        save_root: 결과 저장 경로 - 없으면 job 생성자가 만듦.
        meta: 기능 설정 이름 -> 기능 설정. launcher 가 지어 `Run` 에 넘김 - job 생성자는 안 받음.
    """

    log: Log_Config | None = field(default_factory=Default_log)
    workspace: str = ""
    save_root: str = ""
    meta: dict[str, Any] = field(default_factory=dict)


class _Error_counter(logging.Handler):
    """ERROR 이상 record 를 셈. handler 라서 하위 logger 에서 올라온 record 도 봄 - logger filter 는 못 봄."""

    def __init__(self) -> None:
        super().__init__(logging.ERROR)
        self.count = 0

    def emit(self, record: logging.LogRecord) -> None:
        self.count += 1


class Job:
    """작업 하나. 사용처가 상속해 `Work` 를 구현 - 기능 객체는 그 안에서 기능 설정으로 지음. `JOBS` 에 등록.

    Attributes:
        name: job 이름 - launcher meta 의 작업 이름. 결과의 key.
        config: 작업 구성 설정 - `meta` 는 빔.
        workspace: job 이 도는 자리. 자기 파일 기록은 그 아래 `LOG_DIR`.
        save_root: 결과 저장 기본 위치.
        save_path: 이번 `Run` 의 결과 저장 경로 - `_Make_save_path`. 기능 설정을 남기는 자리. `Run` 전에는 None.
        log: 이 작업의 logger(`job.<이름>`). 실패는 `log.error` 또는 예외.
        started: 이번 `Run` 의 시작 시각 - `Begin_run`. `Run` 전에는 빔.
    """

    def __init__(self, name: str, workspace: str | Path, **kwarg: Any) -> None:
        """작업 구성 설정을 짓고 `workspace`, `save_root` 를 확인. 기능 설정은 안 받음 - `Run` 에서.

        Args:
            name: job 이름.
            workspace: job 이 도는 자리.
            **kwarg: 작업 구성 설정의 나머지 칸.

        Raises:
            ValueError: `meta` 를 받음, `save_root` 가 빔.
            TypeError: 설정 짓기 그대로 - 모르는 칸, 칸 값 타입.
            FileNotFoundError: `workspace` 폴더 없음.
        """
        if "meta" in kwarg:
            raise ValueError(f"{name}: process configs go to Run, not to the job")
        self.config = Job_Config.From_dict({**kwarg, "workspace": str(workspace)}, name)
        self.workspace = Path(workspace)
        if not self.workspace.is_dir():
            raise FileNotFoundError(f"{self.workspace}: job workspace not found")
        if not self.config.save_root:
            raise ValueError(f"{name}: save_root is empty")
        self.save_root = Path(self.config.save_root)
        self.save_path: Path | None = None
        self.name = name
        self.log = logging.getLogger(f"job.{name}")
        self.started = ""
        self._stop = threading.Event()

    def Work(self, **kw_function_configs: Base_Config) -> None:
        """일. 사용처가 구현. 결과는 `save_path` 에. 긴 일은 `stopped` 를 보고 일찍 끝냄.

        Args:
            **kw_function_configs: 기능 설정 이름 -> 기능 설정.
        """
        raise NotImplementedError(f"{type(self).__name__}.Work")

    def Outcome(self, errors: int) -> tuple[int, str]:
        """이번 실행의 `(코드, 내용)`. 사용처가 override 해 코드와 내용을 자기 것으로 선언.

        코드 0 정상 종료, 1 이상은 `CODES` 의 뜻.
        기본 : 멈춤 요청이 있으면 `STOPPED` - 멈춤 중 오류도 멈춤으로, ERROR 기록이 있으면 `FAILED`, 둘 다 없으면 `(OK, "Done")`.

        Args:
            errors: 이번 실행의 ERROR 기록 수.
        """
        if self.stopped:
            return STOPPED, CODES[STOPPED]
        if errors:
            return FAILED, f"{CODES[FAILED]} - {errors} error records"
        return OK, "Done"

    def Run(self, **kw_function_configs: Base_Config) -> dict[str, Result]:
        """시작 시각을 정하고 자기 기록 선언을 걸고, 결과 저장 경로를 만들고(`_Make_save_path`) 기능 설정을 남긴 뒤(`_Keep`) `Work`.
        예외는 `log.exception` 으로 남기고 실패로 - 다시 던지지 않음.

        경로를 못 만들거나 남은 기능 설정과 정체성이 다르면 `Work` 없이 실패. 아래 logger 의 ERROR 도 셈 - 아래에 자기 선언이 있어도. 선언은 끝나면 뗌.

        Args:
            **kw_function_configs: 기능 설정 이름 -> 기능 설정. 그대로 `Work` 에.

        Returns:
            `{이름: (코드, 기능 설정 Hash, 내용)}` - `Outcome`.

        Raises:
            ValueError: 자기 기록 선언이 틀림 - `Attach` 그대로. `Work` 전에.
        """
        self.started = Begin_run()
        if self.config.log is not None:
            Attach(self.log.name, self.config.log, self.workspace / LOG_DIR)
        _counter = _Error_counter()
        self.log.addHandler(_counter)
        self.log.info("work started", extra={"job": self.name, "started": self.started})
        _start = time.monotonic()
        try:
            self.save_path = self._Make_save_path(**kw_function_configs)
            self._Keep(kw_function_configs)
            self.Work(**kw_function_configs)
        except Exception:
            self.log.exception("work raised")
        finally:
            self.log.removeHandler(_counter)

        _code, _content = self.Outcome(_counter.count)
        self.log.info(
            "work done" if _code == OK else "work failed",
            extra={"job": self.name, "code": _code, "errors": _counter.count, "stopped": self.stopped,
                   "seconds": round(time.monotonic() - _start, 3)},
        )
        if self.config.log is not None:
            Detach(self.log.name)
        self._stop.clear()
        return {self.name: (_code, Hash_of(kw_function_configs), _content)}

    def _Make_save_path(self, **kw_function_configs: Base_Config) -> Path:
        """이번 실행의 결과 저장 경로를 정하고 만듦. `Run` 안에서만 부름.

        기본은 `save_root` 그대로. 사용처가 override 해 기능 설정으로 그 아래 자리를 정함(기능 설정 hash 등).

        Args:
            **kw_function_configs: 기능 설정 이름 -> 기능 설정.

        Raises:
            OSError: 못 만듦.
        """
        self.save_root.mkdir(parents=True, exist_ok=True)
        return self.save_root

    def _Keep(self, function_configs: dict[str, Base_Config]) -> None:
        """기능 설정을 `save_path` 의 `CONFIG_FILE` 에 남김. 이미 있으면 정체성 비교 - `unit.Diff`.

        Raises:
            ValueError: 남은 파일을 못 읽음, 정체성이 다름 - 다른 경로를 모두 담음.
        """
        _path = cast(Path, self.save_path) / CONFIG_FILE
        if not _path.is_file():
            Write_to(_path, Walk(function_configs, Walk_rule()))   # key 는 필드 이름 - Diff 와 같게
            return
        _ok, _saved = Read_from(_path)
        if not _ok or not isinstance(_saved, dict):
            raise ValueError(f"{_path}: cannot read a mapping")
        _diff = Diff(_saved, function_configs)
        if _diff:
            raise ValueError(f"{self.save_path}: process configs differ from the saved ones at {', '.join(_diff)}")

    def stop(self) -> None:
        """멈춤 요청. `Work` 가 `stopped` 를 보고 끝냄 - 강제로 끊지 않음. `Run` 전에 온 요청도 그 실행에 듦."""
        self._stop.set()

    @property
    def stopped(self) -> bool:
        """이번 실행에 멈춤 요청이 왔나. `Run` 이 끝나면 지움 - 다음 실행에 안 넘어감."""
        return self._stop.is_set()


#: job 클래스 등록표 - 이름은 launcher meta 의 작업 이름. 사용처가 `@JOBS.Register_module(이름)`.
JOBS = Registry[type[Job]]("job", Job)
