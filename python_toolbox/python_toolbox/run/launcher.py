"""실행 준비와 띄우기 - launcher 설정으로 자기 설정과 meta 공간을 만들고, `Run` 때 job 마다 설정을 지어 자기 프로세스로 띄우고, 결과가 들어오는 대로 기록.

launcher 설정은 진입점마다 하나, meta 와 따로 - 클래스는 `config` annotation, `config_type` 없음. 사용처는 상속해 선언만.
launcher 설정은 파일, dict 중 하나 또는 둘 - 둘이면 dict 가 바탕, 파일의 값으로 덮음.
meta 공간은 하나 - 맨 위 key 가 작업 이름, 값이 작업 구성 설정(`Job_Config`), 그 `meta` 아래 기능 설정. `${...}` 는 공간 전체에서 풂.
`file@` 는 값이 나온 쪽 기준 - 파일은 그 폴더, dict 는 받은 폴더.
job 클래스는 작업 이름으로 `JOBS`, 기능 설정 클래스는 `config_type` 으로 `CONFIGS`. 등록되려면 그 모듈이 먼저 import 되어야 함 - 사용처 몫.
`Run` 은 고른 job(비면 meta 전부)의 작업 구성 설정, 기능 설정, job 클래스를 먼저 지은 뒤 띄움 - 하나라도 실패하면 아무것도 안 띄움.
job 은 자기 프로세스에서 `(이름, 바탕 경로, **작업 구성 칸)` 으로 지어지고 `Run(**job 인자, **기능 설정)` - job 은 launcher 를 모름.
job 경로 바탕 둘은 launcher 가 줌 - 바탕 경로(작업마다 `workspace` 또는 `<workspace>/<save_path>`, `job_bases`), 저장 바탕
`<workspace>/<save_path>`. meta 의 작업에는 경로 칸 없음.
job 인자는 이번 실행만의 값 - job 클래스 `Run` 의 이름 있는 인자. 이름은 띄우기 전에 그 시그니처로 봄, 값은 job 이 봄.
job 프로세스는 launcher 가 사라지면 같이 끝남 - `Follow_parent`.
멈춤은 요청만(`Stop`) - job 마다의 pipe 로 보내고, job 프로세스가 받아 `job.stop()`. 끝내는 것은 job.
launcher 기록(`LAUNCHER_LOGGER`)은 둘만 - 띄움(이름, 시각), 결과(이름, 코드, 내용). 세부는 job 기록.
기능 설정은 `config_type` 이 있는 dict 면 설정으로 짓고, 아니면 단순한 값 그대로.
기록은 launcher, job 이 따로 - launcher 는 자기 `workspace` 아래 `LOG_DIR`, job 은 자기 자리 아래.
진입 둘 - CLI 는 `Main(argv)`(argv 를 잘라 짓고 돌림, 종료 코드는 0 아닌 job 수), 코드는 생성자 + `Run(names, job_args, job_bases)`.
결과 없이 끝난 job 프로세스 - 신호로 끊겼으면 `KILLED`, 스스로 끝났으면 그 `exitcode`, 0 이면 `FAILED`.
"""
from __future__ import annotations

import inspect
import logging
import multiprocessing
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from multiprocessing.connection import Connection, wait
from pathlib import Path
from typing import Any, cast, get_type_hints

from ..config import Base_Config, Config_Space
from .job import JOBS, Code, Job, Job_Config, Result
from .log import LOG_DIR, Attach, Begin_run, Default_log, Log_Config
from .process import START_METHOD, Follow_parent
from .unit import Unit_Config

#: launcher 자기 기록의 logger 이름.
LAUNCHER_LOGGER = "launcher"


class Job_Base(str, Enum):
    """job 에 줄 바탕 경로 - 작업마다 고름."""

    #: launcher `workspace`.
    WORKSPACE = "workspace"
    #: `<workspace>/<save_path>` - 고르지 않은 작업의 기본.
    SAVE_PATH = "save_path"


@dataclass
class Launcher_Config(Unit_Config):
    """launcher 설정의 부모. 사용처가 상속해 자기 칸을 더함.

    Attributes:
        log: launcher 자기 기록의 선언. 기본 `Default_log`.
        project_name: 프로젝트 이름 - 데이터.
        workspace: launcher 자기 자리 - 있어야 함. 그 아래 `LOG_DIR` 에 자기 기록. job 경로의 바탕.
        save_path: 저장 바탕 - `workspace` 기준. 비면 `workspace`. job 저장 위치는 그 아래.
        meta: 작업 이름 -> 작업 구성 설정. `file@`, `config@`, `${경로}` 를 씀 - `Config_Space` 가 펼치고 풂.
    """

    log: Log_Config | None = field(default_factory=Default_log)
    project_name: str = ""
    workspace: str = ""
    save_path: str = ""
    meta: dict[str, Any] = field(default_factory=dict)


class Launcher:
    """실행 준비와 띄우기. 사용처가 상속해 `config` 타입을 좁힐 수 있음.

    Attributes:
        config: launcher 설정에서 지은 자기 설정.
        space: meta 공간 - 값 변경은 여기에(`space.Override`).
        workspace: launcher 자기 자리.
        save_path: 저장 바탕 - `<workspace>/<save_path>`.
        log: launcher 자기 기록의 logger.
    """

    config: Launcher_Config

    def __init__(
        self, meta_path: str | Path | None = None, overrides: Sequence[str] = (), *,
        meta: dict[str, Any] | None = None, meta_folder: str | Path | None = None,
    ) -> None:
        """launcher 설정의 dict 로 자기 설정을 짓고, `workspace` 를 확인하고, 그 `meta` 칸과 덮어쓰기로 공간을 만듦.

        dict 는 `meta`, 파일(`meta_path`) 중 하나 또는 둘. 둘이면 `meta` 가 바탕, 파일의 값으로 덮음 - dict 는 안쪽까지.

        Args:
            meta_path: launcher 설정 파일의 경로. 안의 `file@` 는 그 파일의 폴더 기준.
            overrides: 공간의 `경로=값`. `file@` 는 cwd 기준.
            meta: launcher 설정 dict. 안의 `file@` 는 `meta_folder` 기준.
            meta_folder: `meta` 의 `file@` 기준 폴더. 비면 cwd.

        Raises:
            TypeError: `meta` 가 dict 아님. 설정 짓기의 오류 그대로 - 모르는 칸, 칸 값 타입.
            FileNotFoundError: launcher 설정 파일 없음, `workspace` 폴더 없음. 공간의 펼침 오류 그대로.
            ValueError: `meta_path`, `meta` 둘 다 없음, `workspace` 가 빔. launcher 설정 파일을 못 읽음, 최상위가 dict 아님.
                공간의 덮어쓰기 오류 그대로.
        """
        if meta_path is None and meta is None:
            raise ValueError("launcher needs meta_path or meta")
        if meta is not None and not isinstance(meta, dict):
            raise TypeError(f"meta must be a mapping - got {type(meta).__name__}")

        _meta_space = Config_Space(meta, meta_folder)   # 바탕 - file@ 는 meta_folder 기준
        if meta_path is not None:
            _meta_space.Load(meta_path)                 # 덮음 - file@ 는 그 파일의 폴더 기준
        self.config = get_type_hints(type(self))["config"].From_dict(_meta_space.Get(raw=True))
        if not self.config.workspace:
            raise ValueError("launcher workspace is empty")
        self.workspace = Path(self.config.workspace)
        if not self.workspace.is_dir():
            raise FileNotFoundError(f"{self.workspace}: launcher workspace not found")
        self.save_path = self.workspace / self.config.save_path
        self.space = Config_Space(self.config.meta)
        self.space.Override(list(overrides))

        (self.workspace / LOG_DIR).mkdir(exist_ok=True)
        self.log = logging.getLogger(LAUNCHER_LOGGER)
        #: 도는 job 이름 -> 멈춤 요청을 보낼 pipe. `Run` 이 채우고 비움, `Stop` 은 다른 스레드에서 읽음.
        self._stops: dict[str, Connection] = {}
        self._stops_lock = threading.Lock()

    @classmethod
    def Main(cls, argv: Sequence[str]) -> int:
        """CLI 진입 - argv 를 잘라 launcher 를 짓고 고른 job 을 돌림. 첫 항목은 launcher 설정 파일, `=` 가 있으면 meta 의
        `경로=값`, 없으면 돌릴 job 이름 - 이름이 없으면 meta 전부.

        예 : `launcher.yaml train broken train.max_iters=10`

        Returns:
            종료 코드 - 0 이 아닌 코드로 끝난 job 수, 255 에서 멈춤.

        Raises:
            ValueError: argv 가 빔. 그 밖은 생성자, `Run` 그대로.
        """
        if not argv:
            raise ValueError("no launcher config file in argv")
        _overrides = [_a for _a in argv[1:] if "=" in _a]
        _names = [_a for _a in argv[1:] if "=" not in _a]
        _results = cls(argv[0], _overrides).Run(_names or None)
        return min(255, sum(1 for _code, _ in _results.values() if _code != 0))

    def Run(
        self, names: Sequence[str] | None = None,
        job_args: Mapping[str, Mapping[str, Any]] | None = None,
        job_bases: Mapping[str, Job_Base | str] | None = None
    ) -> dict[str, Result]:
        """고른 job 마다 작업 구성 설정, 기능 설정, job 클래스를 짓고, 자기 기록 선언을 걸고, job 마다 프로세스를 띄움.
        결과가 들어오는 대로 기록. 저장 바탕이 없으면 띄우기 전에 만듦.

        결과 없이 끝난 job 프로세스 - 신호로 끊겼으면 `KILLED`(내용에 신호 번호), 스스로 끝났으면 그 `exitcode`, 0 이면 `FAILED`.

        Args:
            names: 돌릴 작업 이름 - meta 의 맨 위 key. 비면 meta 의 작업 전부.
            job_args: 작업 이름 -> 그 job `Run` 의 이름 있는 인자. 없는 작업은 빔.
            job_bases: 작업 이름 -> job 에 줄 바탕 경로. 없는 작업은 `Job_Base.SAVE_PATH`.

        Returns:
            작업 이름 -> `(코드, 내용)`.

        Raises:
            KeyError: meta 에 없는 이름, `JOBS` 에 없는 이름, 돌리지 않는 작업의 job 인자, 바탕. 그 밖은 아래와 같음 - 모두 띄우기 전에.
            KeyError, ValueError, TypeError: 작업 구성 설정, 기능 설정 짓기 그대로.
            ValueError: job `Run` 에 없는 job 인자 이름, 기능 설정과 겹치는 이름, 모르는 바탕, meta 의 작업에 경로 칸.
                자기 기록 선언이 틀림 - `Attach` 그대로.
        """
        _names = list(self.space.Get()) if names is None else list(names)
        _args = {_k: dict(_v) for _k, _v in (job_args or {}).items()}
        _bases = {_k: Job_Base(_v) for _k, _v in (job_bases or {}).items()}
        _idle = sorted((set(_args) | set(_bases)) - set(_names))
        if _idle:
            raise KeyError(f"job args or bases for jobs not run: {_idle}")
        _jobs = {_name: self._Prepare(_name, _bases.get(_name, Job_Base.SAVE_PATH)) for _name in _names}
        for _name, (_cls, _, _, _functions) in _jobs.items():
            _Check_job_args(_name, _cls, _args.get(_name, {}), _functions)
        self.save_path.mkdir(parents=True, exist_ok=True)

        Begin_run()
        if self.config.log is not None:
            Attach(LAUNCHER_LOGGER, self.config.log, self.workspace / LOG_DIR)

        _ctx = multiprocessing.get_context(START_METHOD)
        _pending: dict[Connection, tuple[str, Any]] = {}
        for _name, (_cls, _workspace, _kwarg, _functions) in _jobs.items():
            _recv, _send = _ctx.Pipe(duplex=False)
            _stop_recv, _stop_send = _ctx.Pipe(duplex=False)
            _proc = _ctx.Process(target=_Run_job,
                                 args=(_name, _cls, _workspace, _kwarg, _args.get(_name, {}), _functions, _send,
                                       _stop_recv),
                                 name=f"job-{_name}")
            _proc.start()
            _send.close()
            _stop_recv.close()
            _pending[_recv] = (_name, _proc)
            with self._stops_lock:
                self._stops[_name] = _stop_send
            self.log.info("job launched", extra={"job": _name, "pid": _proc.pid})

        _results: dict[str, Result] = {}
        while _pending:
            for _ready in wait(list(_pending)):
                _conn = cast(Connection, _ready)
                _name, _proc = _pending.pop(_conn)
                try:
                    _out = _conn.recv()
                except EOFError:
                    _proc.join()
                    _out = {_name: _No_result(_proc.exitcode)}
                _conn.close()
                _proc.join()
                with self._stops_lock:
                    self._stops.pop(_name).close()
                for _n, (_code, _content) in _out.items():
                    self.log.log(logging.INFO if _code == 0 else logging.ERROR, "job ended",
                                 extra={"job": _n, "code": _code, "content": _content})
                _results.update(_out)
        return _results

    def _Prepare(self, name: str, base: Job_Base) -> tuple[type[Job], str, dict[str, Any], dict[str, Any]]:
        """작업 하나의 `(job 클래스, 바탕 경로, 작업 구성 나머지 칸, 기능 설정들)`. 저장 바탕은 나머지 칸의 `save_root`.

        작업 구성 설정은 `config_type` 으로 `CONFIGS` 에서 - `Job_Config` 하위. 기능 설정은 `<이름>.meta.<기능>` 마다 `_Function`.

        Raises:
            KeyError: meta 에 없는 이름, `JOBS` 에 없는 이름, `CONFIGS` 에 없는 `config_type`. 기능 설정 짓기 그대로.
            ValueError: `config_type` 이 빔, meta 의 작업에 경로 칸(`workspace`, `save_root`). 작업 구성 설정, 기능 설정 짓기 그대로.
            TypeError: `Job_Config` 하위 아님. 작업 구성 설정, 기능 설정 짓기 그대로.
        """
        _config = self.space.Build(name, Job_Config)
        if _config.workspace or _config.save_root:
            raise ValueError(f"{name}: job paths are set by the launcher - remove workspace, save_root from the meta")
        _functions = {_k: self._Function(f"{name}.meta.{_k}") for _k in _config.meta}
        _base = self.workspace if base is Job_Base.WORKSPACE else self.save_path
        return JOBS.Get(name, Job), str(_base), {**_config.Job_kwarg(), "save_root": str(self.save_path)}, _functions

    def _Function(self, at: str) -> Any:
        """기능 설정 하나 - `config_type` 이 있는 dict 면 설정으로 지음, 아니면 참조만 푼 값 그대로.

        Raises:
            KeyError, ValueError, TypeError: 공간의 `Get`, `Build` 그대로.
        """
        _value = self.space.Get(at)
        if isinstance(_value, dict) and _value.get("config_type"):
            return self.space.Build(at, Base_Config)
        return _value

    def Stop(self) -> None:
        """도는 job 마다 멈춤 요청을 보냄. 다른 스레드에서 불러도 됨 - `Run` 은 막혀 있는 동안. 도는 job 이 없으면 할 일 없음.

        job 이 끝나는 것은 그 job 의 `Work` 가 `stopped` 를 본 뒤 - 결과 코드는 `Outcome` 이 정함(기본 `Code.STOPPED`).
        """
        with self._stops_lock:
            for _name, _conn in self._stops.items():
                try:
                    _conn.send(True)
                except BrokenPipeError:  # 결과를 보내고 막 끝난 job - 멈출 것 없음
                    continue
                self.log.info("job stop requested", extra={"job": _name})


def _Check_job_args(name: str, job_cls: type[Job], args: dict[str, Any], function_configs: dict[str, Any]) -> None:
    """job 인자 이름이 job `Run` 의 이름 있는 인자인지, 기능 설정과 안 겹치는지 - `**` 에 흡수되는 오타를 막음.

    Raises:
        ValueError: `Run` 에 없는 이름, 기능 설정과 겹치는 이름.
    """
    _named = {_k for _k, _p in inspect.signature(job_cls.Run).parameters.items()
              if _k != "self" and _p.kind in (_p.POSITIONAL_OR_KEYWORD, _p.KEYWORD_ONLY)}
    _unknown = sorted(set(args) - _named)
    if _unknown:
        raise ValueError(f"{name}: {job_cls.__name__}.Run takes no job args {_unknown}")
    _both = sorted(set(args) & set(function_configs))
    if _both:
        raise ValueError(f"{name}: job args also given as function configs {_both}")


def _Run_job(name: str, job_cls: type[Job], workspace: str, kwarg: dict[str, Any], args: dict[str, Any],
             function_configs: dict[str, Any], conn: Connection, stop: Connection) -> None:
    """job 프로세스 하나 - launcher 를 따라 끝나게 하고, job 을 짓고, 멈춤 요청을 듣는 스레드를 걸고, job 인자와 기능 설정으로
    돌려 결과를 보냄.

    짓기, 기록 선언이 실패하면 그 사유를 결과로. spawn 대상이라 모듈 함수.
    """
    Follow_parent()
    try:
        _job = job_cls(name, workspace, **kwarg)
        threading.Thread(target=_Listen_stop, args=(stop, _job), name=f"stop-{name}", daemon=True).start()
        _out = _job.Run(**args, **function_configs)
    except Exception as _e:  # noqa: BLE001 - 짓기 실패도 결과로 보냄, 다시 던지면 부모는 사유를 모름
        _out = {name: (Code.FAILED, f"{type(_e).__name__}: {_e}")}
    conn.send(_out)
    conn.close()


def _No_result(exitcode: int | None) -> tuple[int, str]:
    """결과 없이 끝난 job 프로세스의 `(코드, 내용)`. `exitcode` 의 음수는 Python 이 붙인 신호 표시(-N)."""
    if exitcode is not None and exitcode < 0:
        return Code.KILLED, f"job process killed by signal {-exitcode}"
    return (exitcode or Code.FAILED), "job process ended without a result"


def _Listen_stop(stop: Connection, job: Job) -> None:
    """멈춤 요청 하나를 기다려 `job.stop()`. 부모가 pipe 를 닫으면(job 이 끝남) 그냥 끝."""
    try:
        stop.recv()
    except EOFError:
        return
    job.stop()
