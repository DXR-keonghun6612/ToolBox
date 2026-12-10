"""실행 단위의 설정 - 객체 하나의 설정 노드. 자기 기록 선언(`log`), 정체성은 `Data_Schema` 의 것.

설정 트리는 재귀 - launcher 설정이 root, 그 아래 job, 그 아래 job 이 짓는 객체. 노드마다 같은 꼴.
`config_type`, `object_type` 은 정체성 안 - 고른 클래스가 결과를 바꿈.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from ..config import Base_Config
from ..log import Log_Config


@dataclass
class Unit_Config(Base_Config):
    """실행 단위 하나의 설정. 사용처가 상속해 자기 칸을 더함 - 더한 칸은 정체성.

    Attributes:
        log: 이 단위 logger 의 선언. 없으면 가장 가까운 위 선언을 따름.
    """

    log: Log_Config | None = None

    __exclude_identity__: ClassVar[set[str]] = {"log"}
