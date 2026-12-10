"""파일 읽기, 쓰기 - 확장자로 처리기를 고름(`FILE_PROCESS`). text, JSON, YAML, CSV.

결과는 `File_Result` - 코드가 `Code.OK` 인지로 판단. 지원하지 않는 확장자는 `ValueError`.
새 포맷은 `File_Process` 파생 처리기를 `FILE_PROCESS` 에 등록 하나.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from ._base import File_Code, File_Process, File_Result
from ._csv import Csv
from ._json import Json
from ._text import Text
from ._yaml import Yaml
from .group import Make_the_file_group

#: 소문자 확장자 -> 처리기.
FILE_PROCESS: dict[str, type[File_Process]] = {
    ".txt": Text,
    ".json": Json,
    ".yaml": Yaml,
    ".csv": Csv,
}


def _Processor(file: Path) -> type[File_Process]:
    """확장자의 처리기. 없으면 `ValueError`."""
    _processor = FILE_PROCESS.get(file.suffix.lower())
    if _processor is None:
        raise ValueError(f"{file}: unsupported file extension '{file.suffix}'")
    return _processor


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
