"""toolbox 공용 상수. 다른 모듈을 모름."""
from __future__ import annotations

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
