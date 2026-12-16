"""실행의 결과 코드와 예외 - `Run_Code`, `Job_Error`, `Key_Stopped`. flow 의 맨 아래 - 다른 flow 모듈을 모름."""
from __future__ import annotations

from enum import IntEnum, auto

from ..constant import Code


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
