"""실행 준비와 띄우기 - launcher 설정으로 자기 설정과 meta 를 만들고, `Run` 때 meta 의 job 마다 설정을 지어 자기 프로세스로 띄우고, 결과가 들어오는 대로 기록.

launcher 설정은 진입점마다 하나, meta 와 따로 - 클래스는 `config` annotation, `config_type` 없음. 사용처는 상속해 선언만.
launcher 설정은 파일, dict 중 하나 또는 둘 - 둘이면 dict 가 바탕, 파일의 값으로 덮음.
meta 는 launcher 설정의 `meta` 칸 - 맨 위 key 가 job 이름, 값이 job 설정. 안의 `file@` 는 값이 나온 쪽 기준 - 파일은 그 폴더, dict 는 받은 폴더.
job 설정의 클래스는 `config_type`(`CONFIGS`), job 클래스는 `object_type`(`JOB_REGISTRY`).
`Run` 은 고른 job(비면 meta 전부)의 설정과 job 클래스를 먼저 지은 뒤 띄움 - 하나라도 실패하면 아무것도 안 띄움. meta 가 바뀌면 다음 `Run` 에 반영.
job 은 자기 프로세스에서 `(이름, 그 job 설정, base_dir)` 로 지어지고 돎 - job 은 launcher 를 모름.
멈춤은 요청만(`Stop`) - job 마다의 pipe 로 보내고, job 프로세스가 받아 `job.stop()`. 끝내는 것은 job 의 `Work`.
launcher 기록(`LAUNCHER_LOGGER`)은 둘만 - 띄움(이름, 시각), 결과(이름, 코드, hash, 내용). 세부는 job 기록.
바탕 자리는 job 이 돌 자리 - 그 아래 자리는 job 이 정함. launcher 의 파일 기록은 그 아래 `LOG_DIR`. 설정 파일을 안 남김.
진입 둘 - CLI 는 `Main(argv)`(argv 를 잘라 짓고 돌림, 종료 코드는 0 아닌 job 수), 코드는 생성자 + `Run(names)`.
결과 없이 끝난 job 프로세스 - 신호로 끊겼으면 `KILLED`, 스스로 끝났으면 그 `exitcode`, 0 이면 `FAILED`.
"""
from __future__ import annotations

import logging
import multiprocessing
import threading
from collections.abc import Sequence
from dataclasses import dataclass, field
from multiprocessing.connection import Connection, wait
from pathlib import Path
from typing import Any, ClassVar, cast, get_type_hints

from ..config import Config_Space
from ..registry import Registry
from .job import FAILED, KILLED, Job, Job_Config, Result
from .log import LOG_DIR, Attach, Begin_run, Default_log, Log_Config
from .unit import Unit_Config

#: 바탕 자리의 맨 위 - 실행한 폴더(cwd) 기준.
BASE_ROOT = "./result"
#: launcher 자기 기록의 logger 이름.
LAUNCHER_LOGGER = "launcher"
#: job 프로세스를 띄우는 방식 - 부모의 상태(handler, 열린 자원)를 안 물려받음.
START_METHOD = "spawn"


@dataclass
class Launcher_Config(Unit_Config):
    """launcher 설정의 부모. 사용처가 상속해 자기 칸을 더함.

    Attributes:
        log: launcher 자기 기록의 선언. 기본 `Default_log`.
        project_name: 바탕 자리 경로에 쓰는 이름.
        meta: job 이름 -> 그 job 설정. `file@`, `config@`, `${경로}` 를 씀 - `Config_Space` 가 펼치고 풂.
    """

    log: Log_Config | None = field(default_factory=Default_log)
    project_name: str = ""
    meta: dict[str, Any] = field(default_factory=dict)


class Launcher:
    """실행 준비와 띄우기. 사용처가 상속해 `config` 타입을 좁히고 `JOB_REGISTRY` 를 둠.

    Attributes:
        config: launcher 설정에서 지은 자기 설정.
        space: job 설정의 meta - 값 변경은 여기에(`space.Override`).
        base_dir: job 이 돌 바탕 자리 - `Make_base_dir` 이 정하고 만듦.
        log: launcher 자기 기록의 logger.
    """

    config: Launcher_Config
    #: job 설정의 `object_type` 으로 job 클래스를 부를 registry. 없으면 오류. 설정 클래스는 `CONFIGS`.
    JOB_REGISTRY: ClassVar[Registry | None] = None

    def __init__(
        self, meta_path: str | Path | None = None, overrides: Sequence[str] = (), *,
        meta: dict[str, Any] | None = None, meta_folder: str | Path | None = None,
    ) -> None:
        """launcher 설정의 dict 로 자기 설정을 짓고, 그 `meta` 칸과 덮어쓰기로 공간을 만들고, 바탕 자리를 정함.

        dict 는 `meta`, 파일(`meta_path`) 중 하나 또는 둘. 둘이면 `meta` 가 바탕, 파일의 값으로 덮음 - dict 는 안쪽까지.

        Args:
            meta_path: launcher 설정 파일의 경로. 안의 `file@` 는 그 파일의 폴더 기준.
            overrides: 공간의 `경로=값`. `file@` 는 cwd 기준.
            meta: launcher 설정 dict. 안의 `file@` 는 `meta_folder` 기준.
            meta_folder: `meta` 의 `file@` 기준 폴더. 비면 cwd.

        Raises:
            TypeError: `JOB_REGISTRY` 가 없음, `meta` 가 dict 아님. 설정 짓기의 오류 그대로 - 모르는 칸, 칸 값 타입.
            FileNotFoundError: launcher 설정 파일 없음. 공간의 펼침 오류 그대로.
            ValueError: `meta_path`, `meta` 둘 다 없음. launcher 설정 파일을 못 읽음, 최상위가 dict 아님. 공간의 덮어쓰기 오류 그대로.
        """
        if self.JOB_REGISTRY is None:
            raise TypeError(f"{type(self).__name__}.JOB_REGISTRY is not set")
        if meta_path is None and meta is None:
            raise ValueError("launcher needs meta_path or meta")
        if meta is not None and not isinstance(meta, dict):
            raise TypeError(f"meta must be a mapping - got {type(meta).__name__}")

        _meta_space = Config_Space(meta, meta_folder)   # 바탕 - file@ 는 meta_folder 기준
        if meta_path is not None:
            _meta_space.Load(meta_path)                 # 덮음 - file@ 는 그 파일의 폴더 기준
        self.config = get_type_hints(type(self))["config"].From_dict(_meta_space.Get(raw=True))
        self.space = Config_Space(self.config.meta)
        self.space.Override(list(overrides))

        self.base_dir = self.Make_base_dir()
        (self.base_dir / LOG_DIR).mkdir(exist_ok=True)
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
        return min(255, sum(1 for _code, _, _ in _results.values() if _code != 0))

    def Make_base_dir(self) -> Path:
        """바탕 자리를 정하고 만듦. 이미 있으면 그대로 씀. 사용처가 override 해 자리를 바꿈 - 그 아래 `LOG_DIR` 은 `__init__` 이 만듦.

        `self.config` 는 지어진 뒤 - 설정 값으로 자리를 정해도 됨.

        Returns:
            있는 바탕 자리. 기본 `BASE_ROOT/<project_name>`.
        """
        _dir = Path(BASE_ROOT) / self.config.project_name
        _dir.mkdir(parents=True, exist_ok=True)
        return _dir

    def Run(self, names: Sequence[str] | None = None) -> dict[str, Result]:
        """고른 job 마다 설정과 job 클래스를 고르고, 자기 기록 선언을 걸고, job 마다 프로세스를 띄움. 결과가 들어오는 대로 기록.

        결과 없이 끝난 job 프로세스 - 신호로 끊겼으면 `KILLED`(내용에 신호 번호), 스스로 끝났으면 그 `exitcode`, 0 이면 `FAILED`.

        Args:
            names: 돌릴 job 이름 - meta 의 맨 위 key. 비면 meta 의 job 전부.

        Returns:
            job 이름 -> `(코드, 설정 Hash(), 내용)`.

        Raises:
            KeyError: meta 에 없는 이름. 그 밖은 아래와 같음 - 모두 띄우기 전에.
            KeyError, ValueError, TypeError: job 설정 짓기, 등록 안 된 `object_type`.
            ValueError: 자기 기록 선언이 틀림 - `Attach` 그대로.
        """
        _registry = cast(Registry, self.JOB_REGISTRY)
        _names = list(self.space.Get()) if names is None else list(names)
        _configs: dict[str, Job_Config] = {_name: self.space.Build(_name, Job_Config) for _name in _names}
        _classes: dict[str, type[Job]] = {_n: _registry.Get(_c.object_type, Job) for _n, _c in _configs.items()}

        Begin_run()
        if self.config.log is not None:
            Attach(LAUNCHER_LOGGER, self.config.log, self.base_dir / LOG_DIR)

        _ctx = multiprocessing.get_context(START_METHOD)
        _pending: dict[Connection, tuple[str, Any]] = {}
        for _name, _cls in _classes.items():
            _recv, _send = _ctx.Pipe(duplex=False)
            _stop_recv, _stop_send = _ctx.Pipe(duplex=False)
            _proc = _ctx.Process(target=_Run_job,
                                 args=(_name, _cls, _configs[_name], self.base_dir, _send, _stop_recv),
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
                    _code, _content = _No_result(_proc.exitcode)
                    _out = {_name: (_code, _configs[_name].Hash(), _content)}
                _conn.close()
                _proc.join()
                with self._stops_lock:
                    self._stops.pop(_name).close()
                for _n, (_code, _hash, _content) in _out.items():
                    self.log.log(logging.INFO if _code == 0 else logging.ERROR, "job ended",
                                 extra={"job": _n, "code": _code, "hash": _hash, "content": _content})
                _results.update(_out)
        return _results

    def Stop(self) -> None:
        """도는 job 마다 멈춤 요청을 보냄. 다른 스레드에서 불러도 됨 - `Run` 은 막혀 있는 동안. 도는 job 이 없으면 할 일 없음.

        job 이 끝나는 것은 그 job 의 `Work` 가 `stopped` 를 본 뒤 - 결과 코드는 `Outcome` 이 정함(기본 -1).
        """
        with self._stops_lock:
            for _name, _conn in self._stops.items():
                try:
                    _conn.send(True)
                except BrokenPipeError:  # 결과를 보내고 막 끝난 job - 멈출 것 없음
                    continue
                self.log.info("job stop requested", extra={"job": _name})


def _Run_job(name: str, job_cls: type[Job], config: Job_Config, base_dir: Path, conn: Connection,
             stop: Connection) -> None:
    """job 프로세스 하나 - job 을 짓고, 멈춤 요청을 듣는 스레드를 걸고, 돌려 결과를 보냄.

    짓기, 기록 선언이 실패하면 그 사유를 결과로. spawn 대상이라 모듈 함수.
    """
    try:
        _job = job_cls(name, config, base_dir)
        threading.Thread(target=_Listen_stop, args=(stop, _job), name=f"stop-{name}", daemon=True).start()
        _out = _job.Run()
    except Exception as _e:  # noqa: BLE001 - 짓기 실패도 결과로 보냄, 다시 던지면 부모는 사유를 모름
        _out = {name: (FAILED, config.Hash(), f"{type(_e).__name__}: {_e}")}
    conn.send(_out)
    conn.close()


def _No_result(exitcode: int | None) -> tuple[int, str]:
    """결과 없이 끝난 job 프로세스의 `(코드, 내용)`. `exitcode` 의 음수는 Python 이 붙인 신호 표시(-N)."""
    if exitcode is not None and exitcode < 0:
        return KILLED, f"job process killed by signal {-exitcode}"
    return (exitcode or FAILED), "job process ended without a result"


def _Listen_stop(stop: Connection, job: Job) -> None:
    """멈춤 요청 하나를 기다려 `job.stop()`. 부모가 pipe 를 닫으면(job 이 끝남) 그냥 끝."""
    try:
        stop.recv()
    except EOFError:
        return
    job.stop()
