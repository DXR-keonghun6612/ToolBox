"""text 처리기."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ._base import FILE_PROCESS, File_Code, File_Process


@FILE_PROCESS.Register(".txt")
class Text(File_Process):
    """text 파일 - 구분자로 나눈 글 목록."""

    #: 글이 아닌 값.
    WRITE_ERRORS = {TypeError: File_Code.UNSERIALIZABLE}

    @classmethod
    def _Read(cls, file: Path, enc: str, start: int = 0, delim: str = "\n", **kwarg: Any) -> list[str]:
        """
        Args:
            start: 나눈 뒤 첫 조각의 번호.
            delim: 구분자.
        """
        return file.read_text(enc).split(delim)[start:]

    @classmethod
    def _Write(
        cls, file: Path, data: str | list[str], enc: str,
        anno: list[str] | str | None = None, **kwarg: Any,
    ) -> None:
        """
        Args:
            anno: `data` 앞에 쓰는 머리 줄.
        """
        if not anno:
            _lines = []
        elif isinstance(anno, str):
            _lines = [anno]
        else:
            _lines = list(anno)
        _lines += [data] if isinstance(data, str) else data
        file.write_text("\n".join(_lines), enc)
