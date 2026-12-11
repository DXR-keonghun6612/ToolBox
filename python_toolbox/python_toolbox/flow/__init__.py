"""job 실행 - 키마다 돌림(`Run`), 종료 상태와 실패, 워커 프로세스, CLI. 선언은 `job`, 엮기는 `build`.

키 하나 - `(job, 키)` 잠금, state 채우기(`Job.Take`), 일, 바뀐 field 쓰기(일이 실패해도).
일 - 하위 job 이 있으면 등록 차례대로 `Run`(이 state 가 그들의 부모), 없으면 `Work`.
성공한 하위 job 의 state 는 부모 state 의 같은 이름 field 를 덮어씀.
결과를 보고 반영할 것은 하위 job 을 직접 `Run` - 부모 state 는 안 건드림.

종료 상태 `Result` - `Work` 가 돌려준 것, `Job_Error` 의 코드, `Key_Stopped` 는 `STOPPED`, 그 밖의 예외는 `FAILED`.
워커가 둘 이상이거나 `isolate` 면 키를 워커 프로세스로 나눔 - 워커는 부모를 따라 끝나고, 같은 meta 로 트리를 다시 지어 그 job 을 찾음.
멈춤은 실행의 것 - 부르는 쪽이 `Stop_signal` 로 만들어 `Run` 에 넘김. 하위 job, 워커, `Work` 가 같은 신호를 봄.
"""
from __future__ import annotations

import multiprocessing
import os
import threading
import traceback
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import fields
from enum import IntEnum, auto
from multiprocessing.connection import wait
from multiprocessing.synchronize import Event
from typing import Any

from ..constant import Code, Result
from ..output.log import LOG_DIR, Attach, Begin_run, Detach
from ..schema import Data_Schema
from ..system import File_Lock
from .build import Build, Meta_of
from .job import Job

#: 자식 프로세스를 띄우는 방식 - 부모의 상태(handler, 열린 자원)를 안 물려받음.
START_METHOD = "spawn"
#: 키 state 폴더의 잠금 파일 - `(job, 키)`.
LOCK_FILE = ".lock"

#: 워커가 같은 job 을 다시 지을 재료 - `(맨 위 meta, 경로, 클래스, 바탕, 설정 field)`.
_Spec = tuple[dict[str, Any] | None, str, type[Job], str, dict[str, Any]]


class Run_Code(IntEnum):
    """실행의 결과 코드 - `Code` 다음 값부터. 사용처는 이 뒤에 이어 붙임."""

    #: 멈춤 요청으로 끝남.
    STOPPED = max(Code) + 1
    #: 같은 `(job, 키)` 를 다른 실행이 쥐고 있음.
    LOCKED = auto()


class Job_Error(Exception):
    """키 하나의 일을 그 코드로 끝냄.

    Attributes:
        code: 결과 코드.
    """

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


class Key_Stopped(Exception):
    """키 하나를 도는 중 멈춤이 와서 그만둠 - 실패로 안 셈."""


def Follow_parent() -> None:
    """부모 프로세스가 사라지면 이 프로세스도 바로 끝나게 감시 스레드 하나를 띄움. 자식이 시작할 때 한 번.

    죽은 부모는 자식을 못 끊음(SIGKILL, OOM) - 자식 쪽이 부모 sentinel 을 봄. 사슬로 아래까지, 정리, 유예 없음.

    Raises:
        RuntimeError: `multiprocessing` 자식이 아님 - 따라갈 부모 없음.
    """
    _parent = multiprocessing.parent_process()
    if _parent is None:
        raise RuntimeError("not a multiprocessing child - no parent to follow")
    _watch = threading.Thread(
        target=_Follow, args=(_parent.sentinel,), name="follow-parent", daemon=True)
    _watch.start()


def _Follow(sentinel: int) -> None:
    wait([sentinel])
    os._exit(1)   # 종료 코드를 받을 부모가 없음


def Stop_signal() -> Event:
    """실행 하나의 멈춤 신호 - `set()` 이 멈춤 요청. 스레드, 워커 프로세스가 같이 봄."""
    return multiprocessing.get_context(START_METHOD).Event()


def Run(
    job: Job, keys: Sequence[str] = (), workers: int = 1, isolate: bool = False,
    parent: Data_Schema | None = None, stop: Event | None = None, **values: Any,
) -> dict[str, Result]:
    """`job` 을 키마다 돌림. 맨 위 job 은 시작 시각을 정함, job 에 기록 선언이 있으면 걸고 끝나면 뗌.

    Args:
        job: 돌릴 job.
        keys: 돌릴 키. 비면 `job.Keys()`.
        workers: 워커 프로세스 수. 1 이면 이 프로세스에서 차례로.
        isolate: 워커가 하나여도 워커 프로세스로 - `Work` 가 죽어도 이 프로세스는 남음.
        parent: 부모의 state - `READS` field 를 가져감.
        stop: 멈춤 신호(`Stop_signal`) - 키 사이, 하위 job 사이, `Work` 가 봄. 비면 멈추지 않는 실행.
        **values: 실행 값 - 그 job 의 기능 설정을 덮음. 하위 job 에도 감.

    Returns:
        키 -> 종료 상태. 멈추면 아직 안 돈 키는 빠짐.

    Raises:
        ValueError: `workers` 가 1 미만. 기록 선언이 틀림 - `Attach` 그대로.
    """
    if workers < 1:
        raise ValueError(f"{job.name}: workers must be 1 or more")
    _stop = Stop_signal() if stop is None else stop
    if job.owner is None:
        Begin_run()
    if job.config.log is not None:
        Attach(job.log.name, job.config.log, job.workspace / LOG_DIR)
    try:
        _keys = list(keys) or job.Keys(**{**job.functions, **values})
        if not _keys:
            return {}
        _results: dict[str, Result] = {}
        if not isolate and min(workers, len(_keys)) <= 1:
            for _key in _keys:
                if _stop.is_set():
                    break
                _results[_key] = _Report(job, _key, *_Key(job, _key, parent, values, _stop))
            return _results
        _spec = _Rebuild_spec(job)
        with ProcessPoolExecutor(
            min(workers, len(_keys)), mp_context=multiprocessing.get_context(START_METHOD),
            initializer=_Init_worker, initargs=(_spec, _stop)
        ) as _pool:
            _futures = {_pool.submit(_Work_key, _k, parent, values): _k for _k in _keys}
            for _future in as_completed(_futures):
                _outcome = _future.result()
                if _outcome is not None:
                    _results[_futures[_future]] = _Report(job, _futures[_future], *_outcome)
            return {_k: _results[_k] for _k in _keys if _k in _results}
    finally:
        if job.config.log is not None:
            Detach(job.log.name)


def _Key(
    job: Job, key: str, parent: Data_Schema | None, values: dict[str, Any], stop: Event
) -> tuple[Result, str]:
    """키 하나 - `(종료 상태, trace)`. 잠금을 쥔 동안 state 를 채우고 일한 뒤 바뀐 field 를 씀 - 일이 실패해도."""
    _folder = job.save_root / key
    try:
        _folder.mkdir(parents=True, exist_ok=True)
        with File_Lock(_folder / LOCK_FILE, wait=False):
            _state, _before = job.Take(key, parent)
            try:
                if job.steps:
                    return _Steps(job, key, _state, values, stop), ""
                _result = job.Work(key, _state, parent, stop, **{**job.functions, **values})
                if not isinstance(_result, Result):
                    raise TypeError(
                        f"{type(job).__name__}.Work must return a Result, got {type(_result).__name__}")
                return _result, ""
            finally:
                if _state is not None:
                    _after = _state.Field_hashes()
                    _changed = [_n for _n, _h in _after.items() if _before.get(_n) != _h]
                    if _changed:
                        _state.Save(_folder, _changed)
    except BlockingIOError:
        return Result(Run_Code.LOCKED, f"{job.name}/{key}: locked by another run"), ""
    except Key_Stopped:
        return Result(Run_Code.STOPPED, Run_Code.STOPPED.name), ""
    except Job_Error as _e:
        return Result(_e.code, str(_e)), traceback.format_exc()
    except Exception as _e:  # noqa: BLE001 - 키 하나의 실패가 나머지를 안 막게, 결과와 기록으로
        return Result(Code.FAILED, f"{type(_e).__name__}: {_e}"), traceback.format_exc()


def _Steps(
    job: Job, key: str, state: Data_Schema | None, values: dict[str, Any], stop: Event
) -> Result:
    """하위 job 을 등록 차례대로, 같은 멈춤 신호로. 성공하면 그 state 로 `state` 의 같은 이름 field 를 덮어씀.

    하위 job 이 실패하면 그 종료 상태로 멈춤. 사이에 멈춤 요청이면 `STOPPED`.
    """
    for _step in job.steps:
        if stop.is_set():
            return Result(Run_Code.STOPPED, Run_Code.STOPPED.name)
        _result = Run(_step, [key], parent=state, stop=stop, **values).get(key)
        if _result is None:   # 하위 job 이 키를 돌기 전에 멈춤
            return Result(Run_Code.STOPPED, Run_Code.STOPPED.name)
        if _result.code != Code.OK:
            return Result(_result.code, f"{_step.name}: {_result.reason}")
        _done, _ = _step.Take(key, None)
        if state is not None and _done is not None:
            _shared = {_f.name for _f in fields(state)} & {_f.name for _f in fields(_done)}
            for _name in _shared:
                setattr(state, _name, getattr(_done, _name))
    return Result(Code.OK)


def _Report(job: Job, key: str, result: Result, trace: str) -> Result:
    """키 결과 한 줄 - 성공, 멈춤은 INFO, 그 밖은 ERROR(`code`, `reason`, `trace`)."""
    _extra = {"key": key, "code": int(result.code), "reason": result.reason}
    if result.code in (Code.OK, Run_Code.STOPPED):
        job.log.info("key ended", extra=_extra)
    else:
        job.log.error("key failed", extra={**_extra, "trace": trace})
    return result


def _Rebuild_spec(job: Job) -> _Spec:
    """워커가 같은 job 을 다시 지을 재료. `Build` 로 지은 트리면 맨 위 meta, 아니면 클래스와 설정."""
    _top = job
    while _top.owner is not None:
        _top = _top.owner
    _kwarg = {_k: _v for _k, _v in job.config.Serialize().items() if _k != "workspace"}
    return Meta_of(_top), job.name, type(job), job.config.workspace, _kwarg


#: 워커 프로세스의 job - `_Init_worker` 가 세움.
_WORKER_JOB: Job | None = None
#: 워커 프로세스가 받은 멈춤 신호 - 부모의 실행과 같은 것.
_WORKER_STOP: Event | None = None


def _Init_worker(spec: _Spec, stop: Event) -> None:
    """워커가 설 때 - 부모를 따라 끝나게, job 을 다시 짓고 기록 선언을 검, 멈춤 신호를 쥠."""
    global _WORKER_JOB, _WORKER_STOP
    Follow_parent()
    _meta, _name, _cls, _workspace, _kwarg = spec
    if _meta is not None:
        _job = Build(meta=_meta)
        for _member in filter(None, _name.split("/")):
            _job = getattr(_job, _member)
    else:
        _job = _cls(_name, _workspace, **_kwarg)
    if _job.config.log is not None:
        Attach(_job.log.name, _job.config.log, _job.workspace / LOG_DIR)
    _WORKER_JOB, _WORKER_STOP = _job, stop


def _Work_key(
    key: str, parent: Data_Schema | None, values: dict[str, Any]
) -> tuple[Result, str] | None:
    """워커 안 키 하나. 멈춤 요청 뒤에 받은 키는 안 돌고 None - 결과에서 빠짐."""
    if _WORKER_JOB is None or _WORKER_STOP is None:
        raise RuntimeError("worker job is not set")
    if _WORKER_STOP.is_set():
        return None
    return _Key(_WORKER_JOB, key, parent, values, _WORKER_STOP)


def Main(argv: Sequence[str]) -> int:
    """CLI 진입 - 첫 항목은 meta 파일, `=` 가 있으면 덮어쓰기, 없으면 돌릴 job 이름.

    job 이름은 맨 위 job 의 하위 job - 비면 맨 위 전체.

    Returns:
        종료 코드 - 0 이 아닌 키 결과 수, 255 에서 멈춤.

    Raises:
        ValueError: argv 가 빔.
        AttributeError: 없는 job 이름.
    """
    if not argv:
        raise ValueError("no meta file in argv")
    _top = Build(argv[0], [_a for _a in argv[1:] if "=" in _a])
    _names = [_a for _a in argv[1:] if "=" not in _a]
    _jobs = [getattr(_top, _n) for _n in _names] or [_top]
    _results = [_r for _job in _jobs for _r in Run(_job).values()]
    return min(255, sum(1 for _r in _results if _r.code != Code.OK))
