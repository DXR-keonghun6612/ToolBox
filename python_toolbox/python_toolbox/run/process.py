"""자식 프로세스의 공통 - 띄우는 방식, 부모가 사라지면 같이 끝남.

부모가 사라지면 끝나는 것은 자식 쪽 감시 - 죽은 부모는 자식을 못 끊음(SIGKILL, OOM). 사슬로 아래까지 번짐.
감시는 `multiprocessing` 의 부모 sentinel - OS 에 안 묶임. `multiprocessing` 자식만 - `subprocess` 자식은 그 자식이 따로.
끝은 바로 끊음 - 정리, 유예 없음.
"""
from __future__ import annotations

import multiprocessing
import os
import threading
from multiprocessing.connection import wait

#: 자식 프로세스를 띄우는 방식 - 부모의 상태(handler, 열린 자원)를 안 물려받음.
START_METHOD = "spawn"


def Follow_parent() -> None:
    """부모 프로세스가 사라지면 이 프로세스도 바로 끝나게 감시 스레드 하나를 띄움. 자식이 시작할 때 한 번.

    Raises:
        RuntimeError: `multiprocessing` 자식이 아님 - 따라갈 부모 없음.
    """
    _parent = multiprocessing.parent_process()
    if _parent is None:
        raise RuntimeError("not a multiprocessing child - no parent to follow")
    threading.Thread(target=_Follow, args=(_parent.sentinel,), name="follow-parent", daemon=True).start()


def _Follow(sentinel: int) -> None:
    wait([sentinel])
    os._exit(1)   # 종료 코드를 받을 부모가 없음
