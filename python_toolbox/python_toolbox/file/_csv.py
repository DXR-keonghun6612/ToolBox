"""CSV 처리기 - 머리 줄이 있는 행 dict 목록."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from ._base import FILE_PROCESS, File_Code, File_Process


@FILE_PROCESS.Register(".csv")
class Csv(File_Process):
    """CSV 파일 - 머리 줄이 칸 이름, 행 하나가 dict 하나."""

    READ_ERRORS = {csv.Error: File_Code.PARSE}
    #: `ValueError` 는 칸 이름에 없는 key.
    WRITE_ERRORS = dict.fromkeys((csv.Error, ValueError), File_Code.UNSERIALIZABLE)

    @classmethod
    def _Read(cls, file: Path, enc: str, delimiter: str = ",", **kwarg: Any) -> list[dict[str, Any]]:
        """
        Args:
            delimiter: 칸 구분자.
        """
        with file.open(encoding=enc, newline="") as _f:
            return list(csv.DictReader(_f, delimiter=delimiter))

    @classmethod
    def _Write(
        cls, file: Path, data: list[dict[str, Any]], enc: str,
        delimiter: str = ",", fieldnames: list[str] | None = None, **kwarg: Any
    ) -> None:
        """
        Args:
            delimiter: 칸 구분자.
            fieldnames: 칸 차례, 없으면 첫 행의 key.
        """
        _fields = fieldnames or (list(data[0].keys()) if data else [])
        with file.open(mode="w", encoding=enc, newline="") as _f:
            _writer = csv.DictWriter(_f, fieldnames=_fields, delimiter=delimiter)
            _writer.writeheader()
            _writer.writerows(data)
