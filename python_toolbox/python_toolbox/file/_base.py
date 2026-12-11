"""처리기의 바탕 - 결과 코드 `File_Code`, 결과 `File_Result`, 처리기 부모 `File_Process`, 등록표 `FILE_PROCESS`.

입출력 실패는 처리기가 결과 코드로 바꿔 돌려줌 - 판단은 부르는 쪽.
코드로 바꾸는 것은 반응 표에 있는 예외만, 나머지는 그대로 던짐.
실패는 `python_toolbox.file` logger 로 알림 - 파일 없음은 DEBUG, 나머지는 WARNING 과 traceback.
쓰기는 `<파일 이름>.tmp` 에 쓴 뒤 이름을 바꿈 - 실패하면 tmp 를 지우고 원래 파일은 그대로.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import IntEnum, auto
from pathlib import Path
from typing import Any, ClassVar, Generic, TypeVar

from ..constant import Code, Result
from ..registry import Registry

D = TypeVar("D")

_LOG = logging.getLogger("python_toolbox.file")

#: 쓰는 동안의 임시 파일 - `<파일 이름>` 뒤에 붙음.
TEMP_SUFFIX = ".tmp"


class File_Code(IntEnum):
    """파일 입출력의 결과 코드 - `Code` 다음 값부터."""

    #: 읽을 파일이 없음.
    NOT_FOUND = max(Code) + 1
    #: 권한 부족.
    PERMISSION = auto()
    #: 파일 내용을 그 형식으로 못 읽음 - 문법, 인코딩.
    PARSE = auto()
    #: 값을 그 형식으로 못 씀.
    UNSERIALIZABLE = auto()
    #: 그 밖의 OS 입출력 오류.
    IO = auto()


@dataclass(frozen=True)
class File_Result(Result, Generic[D]):
    """입출력 결과 - `Result` 에 읽은 값을 더함.

    `code` 는 `Code.OK` 또는 `File_Code`, `reason` 은 `<예외 이름>: <문구>`.

    Attributes:
        data: 읽은 값. 쓰기, 실패면 None.
    """

    data: D | None = None


#: 모든 형식의 읽기 반응 - 예외 타입 -> 코드. 위가 좁은 타입.
_BASIC_READ: dict[type[BaseException], IntEnum] = {
    FileNotFoundError: File_Code.NOT_FOUND,
    PermissionError: File_Code.PERMISSION,
    OSError: File_Code.IO,
    UnicodeDecodeError: File_Code.PARSE,
}
#: 모든 형식의 쓰기 반응.
_BASIC_WRITE: dict[type[BaseException], IntEnum] = {
    PermissionError: File_Code.PERMISSION,
    OSError: File_Code.IO,
    UnicodeEncodeError: File_Code.UNSERIALIZABLE,
}


class File_Process(ABC):
    """형식별 처리기의 부모 - 하위 클래스는 `_Read`, `_Write` 와 형식별 반응 표를 줌.

    Attributes:
        READ_ERRORS: 형식별 읽기 반응 - 예외 타입 -> 코드. 공통 반응에 더함.
        WRITE_ERRORS: 형식별 쓰기 반응.
    """

    READ_ERRORS: ClassVar[dict[type[BaseException], IntEnum]] = {}
    WRITE_ERRORS: ClassVar[dict[type[BaseException], IntEnum]] = {}

    @classmethod
    def Read_from(cls, file: Path, enc: str = "UTF-8", **kwarg: Any) -> File_Result[Any]:
        """파일을 읽음.

        Args:
            file: 읽을 파일.
            enc: 인코딩.
            **kwarg: 형식별 읽기 인자.

        Returns:
            성공이면 `(OK, 읽은 값)`, 반응 표의 실패면 `(그 코드, None, 원인)`.

        Raises:
            Exception: 반응 표에 없는 예외.
        """
        try:
            return File_Result(Code.OK, data=cls._Read(file, enc, **kwarg))
        except Exception as _e:
            _code = _Code_of(_e, {**_BASIC_READ, **cls.READ_ERRORS})
            if _code is None:
                raise
            return _Failed("read", file, _code, _e)

    @classmethod
    def Write_to(cls, file: Path, data: Any, enc: str = "UTF-8", **kwarg: Any) -> File_Result[None]:
        """값을 파일에 씀 - `<파일 이름>.tmp` 에 쓴 뒤 이름을 바꿈. 없는 폴더는 만듦.

        Args:
            file: 쓸 파일.
            data: 쓸 값.
            enc: 인코딩.
            **kwarg: 형식별 쓰기 인자.

        Returns:
            성공이면 `(OK)`, 반응 표의 실패면 `(그 코드, None, 원인)` - 원래 파일은 그대로.

        Raises:
            Exception: 반응 표에 없는 예외. tmp 는 지움.
        """
        _temp = file.with_name(file.name + TEMP_SUFFIX)
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            cls._Write(_temp, data, enc, **kwarg)
            _temp.replace(file)
            return File_Result(Code.OK)
        except Exception as _e:
            _code = _Code_of(_e, {**_BASIC_WRITE, **cls.WRITE_ERRORS})
            if _code is None:
                raise
            return _Failed("write", file, _code, _e)
        finally:
            _temp.unlink(missing_ok=True)

    @classmethod
    @abstractmethod
    def _Read(cls, file: Path, enc: str, **kwarg: Any) -> Any:
        """파일 내용을 그 형식으로 읽음."""

    @classmethod
    @abstractmethod
    def _Write(cls, file: Path, data: Any, enc: str, **kwarg: Any) -> None:
        """값을 그 형식으로 `file` 에 씀 - `file` 은 tmp 경로, 이름 바꾸기는 부모."""


#: 처리기 등록표 - 소문자 확장자(`.json`) -> 처리기. 새 포맷은 `@FILE_PROCESS.Register(".npz")`.
FILE_PROCESS = Registry[type[File_Process]]("file process", File_Process)


def _Code_of(error: Exception, table: dict[type[BaseException], IntEnum]) -> IntEnum | None:
    """예외의 코드 - 그 타입에서 위로 가장 가까운 표의 타입. 없으면 None."""
    for _type in type(error).__mro__:
        if _type in table:
            return table[_type]
    return None


def _Failed(act: str, file: Path, code: IntEnum, error: Exception) -> File_Result[Any]:
    """실패를 알리고 결과로 바꿈."""
    _reason = f"{type(error).__name__}: {error}"
    if code is File_Code.NOT_FOUND:
        _LOG.debug("%s %s: %s", act, file, code.name)
    else:
        _LOG.warning("%s %s: %s - %s", act, file, code.name, _reason, exc_info=error)
    return File_Result(code, reason=_reason)
