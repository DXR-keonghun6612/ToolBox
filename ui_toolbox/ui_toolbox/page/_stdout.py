"""프로세스 stdout 받기 - fd 1 을 pipe 로 바꾸고 읽는 스레드 하나. JSON 기록 줄은 듣는 쪽에, 나머지 줄은 원래 stdout 으로.

- 띄운 자식 프로세스(spawn 한 job)는 띄울 때의 fd 1 을 물려받음 - 듣기는 띄우기 전에
- 기록 줄은 python_toolbox `Json_formatter` 한 줄 - `name` 이 있는 JSON 객체. 누구의 기록인지는 `name`
- 프로세스에 하나 - 처음 `Listen` 이 시작, 프로세스 끝까지 둠
- `Drain` 은 그때까지 fd 1 에 쓰인 줄을 다 넘길 때까지 기다림 - 표시 줄 하나를 쓰고 읽는 스레드가 볼 때까지
"""

from __future__ import annotations

import json
import os
import sys
import threading
from collections.abc import Callable
from typing import Any

#: 기록 줄 하나를 받는 쪽.
Sink = Callable[[dict[str, Any]], None]

#: `Drain` 의 표시 줄 앞말 - 기록도 글도 아님, 어디로도 안 넘김.
_DRAIN = b"\x00stdout-drain "

_SINKS: list[Sink] = []
_LOCK = threading.Lock()
#: 원래 stdout 의 fd - 첫 `Listen` 이 정함.
_TERMINAL: int | None = None
#: 기다리는 표시 -> 읽는 스레드가 보면 세움.
_DRAINS: dict[bytes, threading.Event] = {}


def Listen(sink: Sink) -> None:
    """기록 줄을 `sink` 에도 넘김. 처음이면 fd 1 을 pipe 로 바꾸고 읽는 스레드를 띄움. `sink` 는 읽는 스레드에서 불림."""
    global _TERMINAL
    with _LOCK:
        if _TERMINAL is None:
            sys.stdout.flush()   # 바꾸기 전에 쌓인 글은 원래 stdout 으로
            _TERMINAL = os.dup(1)
            _read, _write = os.pipe()
            os.dup2(_write, 1)
            os.close(_write)
            threading.Thread(target=_Read, args=(_read, _TERMINAL), name="stdout-reader", daemon=True).start()
        _SINKS.append(sink)


def Unlisten(sink: Sink) -> None:
    """`sink` 를 뗌. 걸려 있지 않으면 할 일 없음."""
    with _LOCK:
        if sink in _SINKS:
            _SINKS.remove(sink)


def Drain() -> None:
    """지금까지 fd 1 에 쓰인 줄을 읽는 스레드가 다 넘길 때까지 기다림.

    Raises:
        RuntimeError: `Listen` 전 - 읽는 스레드 없음.
    """
    if _TERMINAL is None:
        raise RuntimeError("stdout is not listened")
    _mark = _DRAIN + str(threading.get_ident()).encode() + b"\n"
    _seen = threading.Event()
    with _LOCK:
        _DRAINS[_mark] = _seen
    sys.stdout.flush()
    os.write(1, _mark)
    _seen.wait()


def _Read(read: int, terminal: int) -> None:
    with os.fdopen(read, "rb") as _f:
        for _raw in _f:
            if _raw.startswith(_DRAIN):
                with _LOCK:
                    _DRAINS.pop(_raw).set()
                continue
            _record = _Parse(_raw)
            if _record is None:
                os.write(terminal, _raw)
                continue
            with _LOCK:
                _sinks = list(_SINKS)
            for _sink in _sinks:
                _sink(_record)


def _Parse(raw: bytes) -> dict[str, Any] | None:
    """기록 줄이면 그 dict, 아니면 None."""
    try:
        _value = json.loads(raw)
    except ValueError:   # JSON 아닌 줄 - 기록이 아님
        return None
    return _value if isinstance(_value, dict) and "name" in _value else None
