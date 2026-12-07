"""작업의 바탕 - `(name, workspace, **칸)` 으로 지어지고, `Run(**기능 설정)` 이 기록을 걸고 `Work` 를 돌림. 실패는 그 작업 logger 의 ERROR 기록으로 셈.

설정 두 겹 - 작업 구성 설정(`Job_Config`, 생성자)과 기능 설정(`Run` 의 인자). job 은 launcher 설정의 모양을 모름.
실행 인자는 설정 밖 - 이번 실행만의 값(돌릴 대상, 프로세스 수), 결과를 안 바꿈. 사용처가 `Run` 을 override 해 이름 있는 인자로 받고
기능 설정만 `super().Run` 에 넘김.
기능 설정 묶음의 값은 설정이든 단순한 값이든 됨.
경로 바탕 둘은 launcher 가 줌 - 바탕 경로(`workspace`), 저장 바탕(`save_root`). 바탕 경로는 없으면 생성자가 실패.
job 자리는 생성자가 정함 - `<workspace>/<이름>`(`Locate_workspace`), 저장 위치 `<save_root>/<이름>`(`Locate_save_root`). 다른 자리가 필요한 job 이 override.
job 자리 아래 `LOG_DIR` 에 job 기록, `CACHE_DIR` 에 그 job 만 쓰는 cache(`cache_root`, 만들지 않음).
job 자리, 저장 위치는 없으면 `Run` 이 만들고 기록 선언 뒤에 WARNING.
저장 위치 아래 자리는 `Work` 가 정함.
기능 설정 남기기와 비교는 사용처의 `Work` - 무엇을 비교할지는 사용처가 정함.
`Run` 의 결과는 `{이름: (코드, 내용)}` - `Outcome` 이 정함. 코드는 `Code` - 실행 방식, 사용처는 자기 `IntEnum` 을 이어 붙임.
코드를 매기는 것 둘 - `Fail` 은 기록하고 이어 돎, `Job_Error` 는 던지면 그 코드로 끝남. 겹치면 큰 코드.
진행, 결과, 실패는 모두 logging 으로 남김 - 따로 event 없음. 어느 프로세스에서 돌릴지는 부르는 쪽 몫.
키마다 반복, 워커 풀 같은 실행 방식은 안 가짐 - `key_job`.
멈춤은 요청만(`stop`) - `Work` 가 `stopped` 를 보고 끝냄.
job 클래스는 `JOBS` 에 등록 - 이름은 launcher meta 의 작업 이름.
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import IntEnum, auto
from pathlib import Path
from typing import Any, ClassVar

from ..registry import Registry
from ..schema import Walk, Walk_rule
from .log import LOG_DIR, Attach, Begin_run, Default_log, Detach, Log_Config
from .unit import Unit_Config

#: job 자리 아래 cache 폴더 이름 - 그 job 만 씀.
CACHE_DIR = ".cache"


class Code(IntEnum):
    """결과 코드 - toolbox 공용. 0 정상, 나머지는 실패의 갈래.

    실행 방식, 사용처는 자기 `IntEnum` 을 이 뒤에 이어 붙임 - 첫 멤버는 `max(앞 enum) + 1`, 나머지 `auto()`.
    번호는 선언 차례 - 앞 enum 에 멤버가 늘면 뒤 번호가 밀림. 읽는 쪽은 0 인지와 이름을 봄.
    """

    #: 정상 종료.
    OK = 0
    #: 구분 없는 실패 - 일의 예외, ERROR 기록, 결과 없이 끝난 job 프로세스.
    FAILED = auto()
    #: 멈춤 요청으로 끝남.
    STOPPED = auto()
    #: job 프로세스가 신호로 끊김 - launcher 가 남김.
    KILLED = auto()


#: job 결과 하나 - `(코드, 내용)`.
Result = tuple[int, str]


class Job_Error(Exception):
    """일을 그 코드로 끝내는 지점 - `Run` 이 받아 ERROR 로 남김.

    Attributes:
        code: 결과 코드 - `Code` 또는 이어 붙인 `IntEnum` 의 멤버.
    """

    def __init__(self, code: IntEnum, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class Job_Config(Unit_Config):
    """작업 구성 설정의 부모 - job 을 짓고 돌리는 값. 사용처가 상속해 그 작업의 칸(기본값, 검사)을 더하고 `CONFIGS` 에 등록.

    설정 파일의 `config_type` 이 클래스를 고름 - 같은 job 에 구성이 다른 설정 클래스를 바꿔 끼울 수 있음.

    Attributes:
        log: job 기록의 선언. 기본 `Default_log` - job 자리의 `LOG_DIR` 에 남음, 기록이 없으면 빈 줄. 끄려면 `null`.
        workspace: 바탕 경로 - launcher 가 채움, 있어야 함. job 자리는 그 아래.
        save_root: 저장 바탕 - launcher 가 채움(`<launcher workspace>/<save_path>`). 저장 위치는 그 아래.
        meta: 기능 설정 이름 -> 기능 설정 또는 단순한 값. launcher 가 지어 `Run` 에 넘김 - job 생성자는 안 받음.
    """

    log: Log_Config | None = field(default_factory=Default_log)
    workspace: str = ""
    save_root: str = ""
    meta: dict[str, Any] = field(default_factory=dict)

    def Job_kwarg(self) -> dict[str, Any]:
        """job 생성자의 `**kwarg` - `workspace`, `meta` 를 뺀 칸. 다른 프로세스에서 같은 job 을 다시 지을 때."""
        return {_k: _v for _k, _v in Walk(self, Walk_rule()).items() if _k not in ("workspace", "meta")}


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
        workspace: job 자리 - `Locate_workspace`. 없으면 `Run` 이 만듦. 그 아래 `LOG_DIR` 에 기록.
        save_root: 이 job 의 저장 위치 - `Locate_save_root`. 없으면 `Run` 이 만듦. 그 아래 자리는 `Work` 가 정함.
        cache_root: 이 job 만 쓰는 cache - job 자리 아래 `CACHE_DIR`. 만들지 않음.
        log: 이 작업의 logger(`job.<이름>`). 실패는 `log.error` 또는 예외.
        started: 이번 `Run` 의 시작 시각 - `Begin_run`. `Run` 전에는 빔.
        code: 이번 실행에서 매긴 가장 큰 코드 - `Fail`, `Job_Error`. 없으면 `Code.OK`.
    """

    #: job 자리 아래 기록 폴더 이름. job 마다 override.
    LOG_DIR: ClassVar[str] = LOG_DIR
    #: job 자리 아래 cache 폴더 이름. job 마다 override.
    CACHE_DIR: ClassVar[str] = CACHE_DIR

    def __init__(self, name: str, workspace: str | Path, **kwarg: Any) -> None:
        """작업 구성 설정을 짓고 바탕 경로가 있는지 보고 job 자리, 저장 위치를 정함. 기능 설정은 안 받음 - `Run` 에서.

        설정 클래스는 `kwarg` 의 `config_type` 으로 `CONFIGS` 에서 - `Job_Config` 하위. 없으면 `Job_Config`.

        Args:
            name: job 이름.
            workspace: 바탕 경로.
            **kwarg: 작업 구성 설정의 나머지 칸 - `save_root` 포함.

        Raises:
            ValueError: `meta` 를 받음, `save_root` 가 빔.
            KeyError: `config_type` 이 `CONFIGS` 에 없음.
            TypeError: 설정 짓기 그대로 - `Job_Config` 하위 아님, 모르는 칸, 칸 값 타입.
            FileNotFoundError: 바탕 경로 없음.
        """
        if "meta" in kwarg:
            raise ValueError(f"{name}: function configs go to Run, not to the job")
        self.config = Job_Config.From_dict({**kwarg, "workspace": str(workspace)}, name)
        if not Path(workspace).is_dir():
            raise FileNotFoundError(f"{workspace}: job base path not found")
        if not self.config.save_root:
            raise ValueError(f"{name}: save_root is empty")
        self.name = name
        self.workspace = self.Locate_workspace()
        self.save_root = self.Locate_save_root()
        self.cache_root = self.workspace / self.CACHE_DIR
        self.log = logging.getLogger(f"job.{name}")
        self.started = ""
        self.code: IntEnum = Code.OK
        self._stop = threading.Event()
        #: `Run` 이 앞뒤 사이에 돌리는 일 - 기본 `Work`. 실행 방식이 다른 하위 클래스가 초기화에서 바꿈.
        self._work: Callable[..., Any] = self.Work

    def Locate_workspace(self) -> Path:
        """이 job 의 자리 - 기본 `<바탕 경로>/<이름>`. 다른 자리가 필요한 job 이 override. 만들지 않음."""
        return Path(self.config.workspace) / self.name

    def Locate_save_root(self) -> Path:
        """이 job 의 저장 위치 - 기본 `<저장 바탕>/<이름>`. 다른 자리가 필요한 job 이 override. 만들지 않음."""
        return Path(self.config.save_root) / self.name

    def Work(self, *arg: Any, **kwarg: Any) -> Any:
        """일. 사용처가 구현. 결과는 `save_root` 아래 - 자리는 여기서 정함. 긴 일은 `stopped` 를 보고 일찍 끝냄.

        기능 설정을 남기거나 남은 것과 비교하는 것도 여기 - 무엇을 비교할지는 사용처가 정함(`unit.Diff`).
        인자를 열어 둠 - 사용처가 필요한 기능 설정을 이름 있는 인자로 드러내 override 해도 시그니처 경고가 없게.
        `Run` 은 기능 설정을 이름 -> 값으로만 넘김.

        Args:
            *arg: 사용처 override 의 인자.
            **kwarg: 기능 설정 이름 -> 기능 설정 또는 단순한 값.
        """
        raise NotImplementedError(f"{type(self).__name__}.Work")

    def Fail(self, code: IntEnum, message: str, exc_info: bool = False, **extra: Any) -> None:
        """지점 하나를 ERROR 로 남기고 코드를 매김 - 일은 이어 돎. 겹치면 큰 코드.

        Args:
            code: 결과 코드.
            message: 기록 글.
            exc_info: 지금 처리 중인 예외의 trace 를 붙임.
            **extra: 기록의 `extra`.
        """
        self.code = max(self.code, code)
        self.log.error(message, exc_info=exc_info, extra=extra)

    def Outcome(self, errors: int) -> tuple[int, str]:
        """이번 실행의 `(코드, 내용)`. 내용은 코드 이름.

        멈춤 요청이 있으면 `STOPPED` - 멈춤 중 오류도 멈춤으로. 매긴 코드가 있으면 그 코드, ERROR 기록만 있으면 `FAILED`,
        둘 다 없으면 `(OK, "Done")`.

        Args:
            errors: 이번 실행의 ERROR 기록 수.
        """
        if self.stopped:
            return Code.STOPPED, Code.STOPPED.name
        if self.code != Code.OK:
            return self.code, f"{self.code.name} - {errors} error records"
        if errors:
            return Code.FAILED, f"{Code.FAILED.name} - {errors} error records"
        return Code.OK, "Done"

    def Run(self, **kw_function_configs: Any) -> dict[str, Result]:
        """시작 시각을 정하고, job 자리를 만들고 자기 기록 선언을 걸고, 저장 위치를 만든 뒤 등록된 일(`_work`, 기본 `Work`).
        만든 자리는 WARNING 으로 남김.
        일의 예외는 `log.exception` 으로 남기고 실패로, `Job_Error` 는 그 코드로 - 다시 던지지 않음.

        아래 logger 의 ERROR 도 셈 - 아래에 자기 선언이 있어도. 선언은 끝나면 뗌.

        Args:
            **kw_function_configs: 기능 설정 이름 -> 기능 설정 또는 단순한 값. 그대로 `Work` 에.

        Returns:
            `{이름: (코드, 내용)}` - `Outcome`.

        Raises:
            ValueError: 자기 기록 선언이 틀림 - `Attach` 그대로. 일 전에.
        """
        self.started = Begin_run()
        self.code = Code.OK
        _made = not self.workspace.is_dir()
        self.workspace.mkdir(parents=True, exist_ok=True)   # 기록 선언 전 - 기록 폴더가 그 아래
        if self.config.log is not None:
            Attach(self.log.name, self.config.log, self.workspace / self.LOG_DIR)
        _counter = _Error_counter()
        self.log.addHandler(_counter)
        self.log.info("work started", extra={"job": self.name, "started": self.started})
        if _made:
            self.log.warning("job workspace made", extra={"job": self.name, "path": str(self.workspace)})
        _start = time.monotonic()
        try:
            if not self.save_root.is_dir():
                self.save_root.mkdir(parents=True)
                self.log.warning(
                    "save root made",
                    extra={"job": self.name, "path": str(self.save_root)}
                )
            self._work(**kw_function_configs)
        except Job_Error as _e:
            self.Fail(_e.code, str(_e), exc_info=True)
        except Exception:
            self.log.exception("work raised")
        finally:
            self.log.removeHandler(_counter)

        _code, _content = self.Outcome(_counter.count)
        self.log.info(
            "work done" if _code == Code.OK else "work failed",
            extra={"job": self.name, "code": _code, "errors": _counter.count, "stopped": self.stopped,
                   "seconds": round(time.monotonic() - _start, 3)},
        )
        if self.config.log is not None:
            Detach(self.log.name)
        self._stop.clear()
        return {self.name: (_code, _content)}


    def stop(self) -> None:
        """멈춤 요청. `Work` 가 `stopped` 를 보고 끝냄 - 강제로 끊지 않음. `Run` 전에 온 요청도 그 실행에 듦."""
        self._stop.set()

    @property
    def stopped(self) -> bool:
        """이번 실행에 멈춤 요청이 왔나. `Run` 이 끝나면 지움 - 다음 실행에 안 넘어감."""
        return self._stop.is_set()


#: job 클래스 등록표 - 이름은 launcher meta 의 작업 이름. 사용처가 `@JOBS.Register_module(이름)`.
JOBS = Registry[type[Job]]("job", Job)
