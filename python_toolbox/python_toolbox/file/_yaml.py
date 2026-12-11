"""YAML 처리기."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from ._base import FILE_PROCESS, File_Code, File_Process


class _Smart_Dumper(yaml.Dumper):
    def represent_sequence(self, tag, sequence, flow_style=None):
        if all(not isinstance(v, (dict, list, tuple)) for v in sequence):
            flow_style = True
        return super().represent_sequence(tag, sequence, flow_style=flow_style)


# tuple 을 !!python/tuple 태그 없이 일반 시퀀스로 - 다시 읽으면 list.
_Smart_Dumper.add_representer(
    tuple,
    lambda dumper, data: dumper.represent_sequence("tag:yaml.org,2002:seq", list(data)),
)


@FILE_PROCESS.Register(".yaml")
class Yaml(File_Process):
    """YAML 파일 - 원소가 모두 단순 값인 시퀀스는 한 줄(flow)로 씀."""

    loader = yaml.FullLoader

    READ_ERRORS = {yaml.YAMLError: File_Code.PARSE}
    WRITE_ERRORS = {yaml.YAMLError: File_Code.UNSERIALIZABLE}

    @classmethod
    def _Read(cls, file: Path, enc: str, **kwarg: Any) -> Any:
        with file.open(encoding=enc) as _f:
            return yaml.load(_f, cls.loader)

    @classmethod
    def _Write(cls, file: Path, data: Any, enc: str, indent: int = 4, **kwarg: Any) -> None:
        """
        Args:
            indent: 들여쓰기 칸 수.
        """
        with file.open(mode="w", encoding=enc) as _f:
            yaml.dump(data, _f, indent=indent, sort_keys=False, allow_unicode=True, Dumper=_Smart_Dumper)
