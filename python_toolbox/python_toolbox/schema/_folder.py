"""`Data_Schema` 의 폴더 입출력 - `Save`, `Load`. `_type`, `file` 을 앎.

폴더 꼴 - 작은 field 는 `DATA_FILE` 하나에, schema field 는 `<field 이름><SUFFIX>` 에 그 값의 `Save`. 재귀.
파일 하나로 쓰는 타입(배열 등)은 `Save`, `Load`, `SUFFIX` 를 override.
"""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from ..constant import Code
from ..file import File_Code, Read_from, Write_to
from ._type import _Typed

#: 폴더 꼴에서 작은 field 를 담는 문서.
DATA_FILE = "data.json"


class _Stored(_Typed):
    """폴더에 쓰고 채움 - 선언(기본값)으로 지은 뒤 `Load` 가 있는 것만 덮어 채움."""

    #: `Save` 가 쓰는 자리의 확장자 - 기본(폴더)은 빈 글, 파일 하나로 쓰는 타입이 정함.
    SUFFIX: ClassVar[str] = ""

    def Save(self, path: Path, names: Iterable[str] | None = None) -> None:
        """폴더 `path` 에 씀 - 작은 field 는 `DATA_FILE` 에 합쳐, schema field 는 그 값의 `Save`.

        Args:
            path: 폴더. 없으면 만듦.
            names: 쓸 field 이름. 비면 전부. `__exclude_serialize__` field 는 늘 뺌. 안 쓴 field 는 그대로.

        Raises:
            KeyError: 없는 field 이름.
            OSError: 못 씀 - `Write_to` 의 코드와 원인.
        """
        _small = []
        for _n in self._Names(names):
            _value = getattr(self, _n)
            if isinstance(_value, _Stored):
                _value.Save(path / f"{_n}{type(_value).SUFFIX}")
            else:
                _small.append(_n)
        if not _small:
            return
        _file = path / DATA_FILE
        _kept = Read_from(_file)
        _old = _kept.data if _kept.code is Code.OK else {}
        _done = Write_to(_file, {**_old, **self.Serialize(_small)})
        if _done.code is not Code.OK:
            raise OSError(f"{_file}: cannot write - {_done.code.name}, {_done.reason}")

    def Load(self, path: Path) -> None:
        """폴더 `path` 에 있는 것으로 이 값의 field 를 덮어 채움 - 없는 field 는 그대로.

        Raises:
            ValueError: `DATA_FILE` 을 못 읽음, dict 아님.
            TypeError: field 값 타입이 다름 - `Check`.
        """
        _file = path / DATA_FILE
        _got = Read_from(_file)
        if _got.code is not Code.OK and _got.code is not File_Code.NOT_FOUND:
            raise ValueError(f"{_file}: cannot read - {_got.code.name}, {_got.reason}")
        if _got.code is Code.OK:
            if not isinstance(_got.data, dict):
                raise ValueError(f"{_file}: not a mapping")
            for _n, _v in type(self)._Values(_got.data, str(path)).items():
                setattr(self, _n, _v)
        for _n, (_hint, _) in self.Fields().items():
            _value = getattr(self, _n)
            _kind = type(_value) if isinstance(_value, _Stored) else _hint
            if not (isinstance(_kind, type) and issubclass(_kind, _Stored)):
                continue
            _at = path / f"{_n}{_kind.SUFFIX}"
            if _at.exists():
                if not isinstance(_value, _Stored):
                    _value = _kind()
                _value.Load(_at)
                setattr(self, _n, _value)
        self.Check()
