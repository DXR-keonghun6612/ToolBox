"""타입이 있는 값의 형식과 값 `Data_Schema` - 선언과 변환(`_type`), 정체성(`_identity`), 폴더 입출력(`_folder`).

JSON 기본 값 밖의 값(배열 등)은 그 값을 감싼 하위 클래스가 맡음 - `Digest`, `Save`, `Load` 를 override.
"""
from __future__ import annotations

from dataclasses import dataclass

from ._folder import DATA_FILE, _Stored
from ._identity import _Identified


@dataclass
class Data_Schema(_Identified, _Stored):
    """field 선언이 있는 값의 부모 - 사용처가 상속해 field 를 선언."""


__all__ = ["DATA_FILE", "Data_Schema"]
