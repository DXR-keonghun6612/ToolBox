"""JSON 처리기."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ._base import FILE_PROCESS, File_Code, File_Process


@FILE_PROCESS.Register(".json")
class Json(File_Process):
    """JSON 파일 - 읽으면 JSON 값 그대로."""

    READ_ERRORS = {json.JSONDecodeError: File_Code.PARSE}
    #: `TypeError` 는 JSON 이 모르는 타입, `ValueError` 는 순환 참조.
    WRITE_ERRORS = dict.fromkeys((TypeError, ValueError), File_Code.UNSERIALIZABLE)

    @classmethod
    def _Read(cls, file: Path, enc: str, **kwarg: Any) -> Any:
        with file.open(encoding=enc) as _f:
            return json.load(_f)

    @classmethod
    def _Write(cls, file: Path, data: Any, enc: str, indent: int = 4, **kwarg: Any) -> None:
        """
        Args:
            indent: 들여쓰기 칸 수.
        """
        with file.open(mode="w", encoding=enc) as _f:
            json.dump(data, _f, indent=indent, ensure_ascii=False)
