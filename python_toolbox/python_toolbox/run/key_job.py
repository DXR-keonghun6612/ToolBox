"""키 반복 job - `Job` 위에서 대상 키를 고르고 키마다 같은 일을 돌림. 워커가 둘 이상이면 워커 프로세스 풀.

반복은 `Run` - 사용처는 `Work` 를 키 하나의 일로 구현. 필요하면 `Keys`, `Prepare`, `Finish`, `Init_worker`. 기능 설정은 모두에 같이 감.
실행 인자는 `Run` 의 이름 있는 인자 - `keys`(돌릴 키, 비면 `Keys()` 가 고른 전부), `workers`(워커 프로세스 수, 1 이면 차례로).
차례 - `Prepare` -> 키 고르기 -> 키마다 `Work` -> `Finish`. 키 하나의 실패는 나머지를 안 막음, `Finish` 는 실패한 키가 있어도 부름.
결과 코드 - 키가 하나라도 실패하면 `KEY_FAILED`, `Finish` 가 실패하면 `FINISH_FAILED`. 그 앞(`Prepare`, 키 고르기)의 실패는 `FAILED`.
키 결과는 job logger 한 줄 - `key done`(INFO, `extra` 의 `key`, `values`, `reason`), `key failed`(ERROR, `key`, `reason`, `trace`),
`key stopped`(INFO, `key`).
멈춤은 키 사이 - 워커 풀이면 아직 안 띄운 키를 지움. 키 안에서 멈추는 일은 쓰기 전에 `Key_Stopped`.
워커는 키 단위 - 워커마다 job 을 다시 짓고 기록 선언을 걸고 `Init_worker`. 키 결과는 워커가 돌려주고 부모 job 이 기록.
부모가 사라지면 워커도 끝남 - `Follow_parent`.
"""
from __future__ import annotations

import multiprocessing
import os
import traceback
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from enum import IntEnum, auto
from pathlib import Path
from typing import Any

from .job import Code, Job, Result
from .log import Attach
from .process import START_METHOD, Follow_parent


class Key_Code(IntEnum):
    """키 반복의 결과 코드 - `Code` 다음 값부터."""

    #: 키가 하나 이상 실패 - 키마다의 사유는 `key failed` 기록.
    KEY_FAILED = max(Code) + 1
    #: `Finish` 실패.
    FINISH_FAILED = auto()


#: 키 하나의 결과 - `(성공, 값, 사유, trace)`. 멈춤으로 그만두면 None.
Key_Result = tuple[bool, dict[str, Any], str, str] | None


class Key_Stopped(Exception):
    """키 하나를 도는 중 멈춤이 와서 그만둠 - 실패로 안 셈. 쓰기 전에만 던짐."""


@dataclass
class Done:
    """키 하나가 끝난 결과.

    Attributes:
        values: 키 결과 기록에 실을 값.
        reason: 성공인데 알릴 것.
    """

    values: dict[str, Any] = field(default_factory=dict)
    reason: str = ""


class Key_Job(Job):
    """키를 도는 job. 사용처는 `Work(key, **기능 설정)` 을 구현 - 키 하나의 일, `Done` 을 돌려줌.

    필요하면 `Keys`, `Prepare`, `Finish`, `Init_worker` 를 둠 - 기본은 할 일 없음, `Keys` 는 실패.

    Attributes:
        failed_keys: 이번 실행에서 실패한 키 - 끝난 차례.
    """

    failed_keys: list[str]

    def __init__(self, name: str, workspace: str | Path, **kwarg: Any) -> None:
        """`Job` 과 같음 - `Run` 이 돌리는 일을 키 반복으로 바꿈."""
        super().__init__(name, workspace, **kwarg)
        self._work = self._Loop
        self._keys: list[str] = []
        self._workers = 1

    def Run(self, keys: Sequence[str] = (), workers: int = 1, **kw_function_configs: Any) -> dict[str, Result]:
        """실행 인자를 두고 `Job.Run` - 앞뒤는 같고 일은 키 반복.

        Args:
            keys: 돌릴 키. 비면 `Keys()` 가 고른 전부.
            workers: 워커 프로세스 수. 1 이면 이 프로세스에서 차례로.
            **kw_function_configs: 기능 설정 - `Work`, `Keys`, `Prepare`, `Finish` 에 같이 감.

        Raises:
            TypeError: `keys` 가 글자 목록이 아님, `workers` 가 int 아님.
            ValueError: `workers` 가 1 미만. 그 밖은 `Job.Run` 그대로.
        """
        if isinstance(keys, str) or not all(isinstance(_k, str) for _k in keys):
            raise TypeError(f"{self.name}: keys must be a list of str")
        if isinstance(workers, bool) or not isinstance(workers, int):
            raise TypeError(f"{self.name}: workers must be an int")
        if workers < 1:
            raise ValueError(f"{self.name}: workers must be 1 or more")
        self._keys, self._workers = list(keys), workers
        return super().Run(**kw_function_configs)

    def _Loop(self, **kw_function_configs: Any) -> None:
        """`Prepare` -> 키 고르기 -> 키마다 `Work` -> `Finish`. 워커가 둘 이상이면 워커 풀."""
        self.failed_keys = []
        self.Prepare(**kw_function_configs)
        _keys = self._keys or self.Keys(**kw_function_configs)
        self.log.info("keys chosen", extra={"count": len(_keys)})

        _workers = min(self._workers, len(_keys))
        if _workers <= 1:
            for _i, _key in enumerate(_keys, 1):
                if self.stopped:
                    break
                self.Progress(_key, f"start {_i} / {len(_keys)}")
                self._Report(_key, _Run_key(self, _key, kw_function_configs))
        else:
            _threads = max(1, (os.cpu_count() or 1) // _workers)
            with ProcessPoolExecutor(
                _workers, mp_context=multiprocessing.get_context(START_METHOD), initializer=_Init_worker,
                initargs=(type(self), self.name, self.config.workspace, self.config.Job_kwarg(), _threads),
            ) as _pool:
                _futures = {_pool.submit(_Work_key, _key, kw_function_configs): _key for _key in _keys}
                for _future in as_completed(_futures):
                    if _future.cancelled():   # 멈춤으로 안 띄운 키
                        continue
                    self._Report(_futures[_future], _future.result())
                    if self.stopped:
                        for _left in _futures:
                            _left.cancel()

        try:
            self.Finish(**kw_function_configs)
        except Exception:  # noqa: BLE001 - 코드를 매겨 ERROR 로 남김, 실행은 실패로 끝남
            self.Fail(Key_Code.FINISH_FAILED, "finish failed", exc_info=True)

    def Work(self, key: str, **kw_function_configs: Any) -> Done:
        """키 하나. 사용처가 구현. 실패는 예외로 - 사유가 그 예외의 글. 워커에서도 돎."""
        raise NotImplementedError(f"{type(self).__name__}.Work")

    def Keys(self, **kw_function_configs: Any) -> list[str]:
        """`keys` 없이 불렸을 때 대상 전부. 기본은 실패 - 대상을 고르는 작업만 둠.

        Raises:
            ValueError: 대상을 고르지 않는 작업에 키를 안 줌.
        """
        raise ValueError(f"{self.name}: no keys given and {type(self).__name__} does not choose its own")

    def Prepare(self, **kw_function_configs: Any) -> None:
        """키를 고르기 전 한 번 - 값 검사, 입력 확인. 예외는 실행 실패."""

    def Finish(self, **kw_function_configs: Any) -> None:
        """키를 다 돈 뒤 한 번 - 실패한 키가 있어도 부름. 키마다의 결과를 모아 쓰는 작업이 둠. 예외는 실행 실패."""

    @classmethod
    def Init_worker(cls, threads: int) -> None:
        """워커 프로세스 하나가 설 때 한 번. 프로세스 안 스레드를 제한할 때 둠.

        Args:
            threads: 프로세스마다 스레드 상한 - CPU 수 / 워커 수, 1 이상.
        """

    def Progress(self, key: str, text: str) -> None:
        """진행 줄 하나 - job logger 의 INFO, `extra` 의 `key`."""
        self.log.info(text, extra={"key": key})

    def _Report(self, key: str, result: Key_Result) -> None:
        if result is None:
            self.log.info("key stopped", extra={"key": key})
            return
        _ok, _values, _reason, _trace = result
        if _ok:
            self.log.info("key done", extra={"key": key, "values": _values, "reason": _reason})
            return
        self.failed_keys.append(key)
        self.Fail(Key_Code.KEY_FAILED, "key failed", key=key, reason=_reason, trace=_trace)


#: 워커 프로세스의 job - `_Init_worker` 가 세움.
_WORKER_JOB: Key_Job | None = None


def _Run_key(job: Key_Job, key: str, kw_function_configs: dict[str, Any]) -> Key_Result:
    """키 하나를 `Key_Result` 로. 워커에서도 돎 - 그래서 모듈 함수."""
    try:
        _done = job.Work(key, **kw_function_configs)
    except Key_Stopped:
        return None
    except Exception as _e:  # noqa: BLE001 - 키 하나의 실패가 나머지를 안 막게, 부모가 ERROR 로 기록
        return False, {}, f"{type(_e).__name__}: {_e}", traceback.format_exc()
    return True, _done.values, _done.reason, ""


def _Work_key(key: str, kw_function_configs: dict[str, Any]) -> Key_Result:
    """워커 안 키 하나 - 워커의 job 으로."""
    if _WORKER_JOB is None:
        raise RuntimeError("worker job is not set")
    return _Run_key(_WORKER_JOB, key, kw_function_configs)


def _Init_worker(cls: type[Key_Job], name: str, workspace: str, kwarg: dict[str, Any], threads: int) -> None:
    """워커가 설 때 - 부모를 따라 끝나게, job 을 다시 짓고 그 기록 선언을 걸고, 작업의 `Init_worker`."""
    global _WORKER_JOB
    Follow_parent()
    _WORKER_JOB = cls(name, workspace, **kwarg)
    if _WORKER_JOB.config.log is not None:
        Attach(_WORKER_JOB.log.name, _WORKER_JOB.config.log, _WORKER_JOB.workspace / _WORKER_JOB.LOG_DIR)
    cls.Init_worker(threads)
