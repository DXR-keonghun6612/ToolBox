"""파일 읽기, 쓰기 - 확장자로 처리기를 고름(`FILE_PROCESS`). text, JSON, YAML, CSV.

결과는 `File_Result` - 코드가 `Code.OK` 인지로 판단. 지원하지 않는 확장자는 `ValueError`.
새 포맷은 `File_Process` 파생 처리기를 `@FILE_PROCESS.Register(확장자)` 로 등록 하나.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from . import _csv, _json, _text, _yaml  # noqa: F401 - 등록(`FILE_PROCESS`)
from ._base import FILE_PROCESS, File_Code, File_Process, File_Result
from .group import Make_the_file_group


def _Processor(file: Path) -> type[File_Process]:
    """확장자의 처리기. 없으면 `ValueError`."""
    try:
        return FILE_PROCESS.Get(file.suffix.lower())
    except KeyError:
        raise ValueError(f"{file}: unsupported file extension '{file.suffix}'") from None


def Read_from(file: Path, enc: str = "UTF-8", **kwarg: Any) -> File_Result[Any]:
    """파일을 읽음 - `File_Process.Read_from`. kwarg 는 형식별 읽기 인자."""
    return _Processor(file).Read_from(file, enc, **kwarg)


def Make_dict_from(file: Path, enc: str = "UTF-8", **kwarg: Any) -> File_Result[dict]:
    """`Read_from` - 값이 dict 인 파일. 타입은 보지 않음."""
    return cast(File_Result[dict], Read_from(file, enc, **kwarg))


def Make_list_from(file: Path, enc: str = "UTF-8", **kwarg: Any) -> File_Result[list]:
    """`Read_from` - 값이 list 인 파일. 타입은 보지 않음."""
    return cast(File_Result[list], Read_from(file, enc, **kwarg))


def Write_to(file: Path, data: Any, enc: str = "UTF-8", **kwarg: Any) -> File_Result[None]:
    """값을 파일에 씀 - `File_Process.Write_to`. kwarg 는 형식별 쓰기 인자."""
    return _Processor(file).Write_to(file, data, enc, **kwarg)


__all__ = [
    "FILE_PROCESS",
    "File_Code",
    "File_Result",
    "Make_dict_from",
    "Make_list_from",
    "Make_the_file_group",
    "Read_from",
    "Write_to",
]
