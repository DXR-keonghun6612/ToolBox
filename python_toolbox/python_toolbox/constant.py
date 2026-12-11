"""toolbox 공용 - 결과 코드와 종료 상태. 다른 모듈을 모름."""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, auto


class Code(IntEnum):
    """결과 코드의 바탕 - 0 성공, 나머지는 실패의 갈래.

    각 계층, 사용처는 자기 `IntEnum` 을 이 뒤에 이어 붙임 - 첫 멤버는 `max(앞 enum) + 1`, 나머지 `auto()`.
    번호는 선언 차례 - 갈래가 다른 enum 끼리는 번호가 겹침. 읽는 쪽은 0 인지와 이름을 봄.
    """

    #: 성공.
    OK = 0
    #: 구분 없는 실패.
    FAILED = auto()


@dataclass(frozen=True)
class Result:
    """종료 상태 - 코드와 원인. iterable 아님, field 로 읽음.

    Attributes:
        code: `Code` 또는 이어 붙인 `IntEnum` 의 멤버. 0 이 성공.
        reason: 원인. 성공이면 빈 글이거나 알릴 것.
    """

    code: int
    reason: str = ""
