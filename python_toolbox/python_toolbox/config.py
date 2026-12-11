"""설정 - 부모 `Config`, 등록표 `CONFIGS`, meta 를 들고 설정을 짓는 `Config_Space`.

meta 는 중첩 dict 하나 - 경로는 `.` 로 이음, list 안은 경로 없음.
값 자리의 `file@<경로>` 는 그 파일 내용, `config@<등록 이름>` 은 `{config_type: <등록 이름>}` - 읽을 때 펼침.
`file@` 상대 경로 - 파일 안은 그 파일의 폴더, 처음 dict 는 `meta_folder`, argv 는 cwd.
`${경로}` 는 meta root 기준, 지을 때 풂 - meta 에 적힌 값만 가리킴.
YAML flow list(`[${a}]`) 안의 참조는 못 읽음 - block list 나 따옴표로.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, TypeVar

import yaml

from .constant import Code
from .file import Read_from
from .registry import Registry
from .schema import Data_Schema

#: 값 안의 `${경로}` 하나.
_REF = re.compile(r"\$\{([^${}]+)\}")
#: 값 자리에서 파일 내용으로 펼치는 접두어.
FILE_PREFIX = "file@"
#: 값 자리에서 등록 이름의 설정으로 펼치는 접두어.
CONFIG_PREFIX = "config@"


@dataclass
class Config(Data_Schema):
    """설정의 부모. 생성 때 `Check` 로 field 타입을 검사.

    하위 클래스의 `__post_init__` 은 `super().__post_init__()` 을 부름.

    Attributes:
        config_type: `CONFIGS` 에서 이 노드의 클래스를 고르는 key.
        object_type: 설정과 함께 저장하는 객체 종류 이름.

    Raises:
        TypeError: `Check` 와 같음.
    """

    config_type: str = ""
    object_type: str = ""
    __exclude_extract__: ClassVar[set[str]] = {"config_type", "object_type"}

    def __post_init__(self) -> None:
        self.Check()

    @classmethod
    def From_dict(cls: type[C_Type], data: Any, at: str = "") -> C_Type:
        """`Data_Schema.From_dict` - 클래스는 `config_type` 이 있으면 `CONFIGS` 에서, 없으면 `cls`.

        `CONFIGS` 에서 고른 클래스는 `cls` 의 하위여야 함.

        Raises:
            KeyError: `config_type` 이 `CONFIGS` 에 없음.
            TypeError: 고른 클래스가 `cls` 의 하위 아님. 그 밖은 `Data_Schema.From_dict` 와 같음.
        """
        _key = data.get("config_type") if isinstance(data, dict) else None
        _cls = CONFIGS.Get(_key, cls) if _key else cls
        return super(Config, _cls).From_dict(data, at)


C_Type = TypeVar("C_Type", bound=Config)

#: 설정 클래스 등록표 - `config_type` 값 -> 클래스. 모든 사용처가 한 표 - key 가 겹치면 등록 때 실패.
CONFIGS = Registry[type[Config]]("config", Config)


class Config_Space:
    """meta 하나 - root 설정 파일들을 차례로 겹치고 argv 를 덮음.

    참조는 글 그대로 두고 읽을 때(`Get`, `Build`) 풂.
    기본값은 채우지 않음 - 없는 field 는 지을 때 dataclass 기본값.
    """

    def __init__(
        self, meta: dict[str, Any] | None = None, meta_folder: str | Path | None = None
    ) -> None:
        """Args:
            meta: 처음 meta - 파일 없이 dict 하나로 지을 때. 펼침은 `Load` 와 같음.
            meta_folder: `meta` 안 `file@` 상대 경로의 기준 - 그 dict 를 적은 파일의 폴더.
                비면 cwd.
        """
        self._meta: dict[str, Any] = {}
        if meta is not None:
            _folder = Path(meta_folder) if meta_folder is not None else Path.cwd()
            _Overlay(self._meta, meta, _folder)

    def Load(self, path: str | Path) -> None:
        """root 설정 파일 하나를 meta 에 겹침 - dict 는 안쪽까지, 그 밖은 바꿈. 확장자로 형식을 고름.

        Raises:
            FileNotFoundError: 파일 없음, 펼친 `file@` 의 파일 없음.
            ValueError: 못 읽음, 최상위가 dict 아님, 지원 안 하는 확장자, `file@` 순환.
            KeyError: `config@` 의 등록 이름이 `CONFIGS` 에 없음.
        """
        _data = _Expand(f"{FILE_PREFIX}{path}", Path.cwd(), frozenset())
        _Overlay(self._meta, _data, Path.cwd())

    def Override(self, dotlist: list[str]) -> None:
        """`경로=값` 들로 차례로 그 자리 값을 바꿈. 검사는 지을 때.

        값은 YAML 스칼라 규칙(`50` -> int, `true` -> bool).
        중간 dict 는 없으면 만듦. `file@` 의 상대 경로는 cwd 기준.

        Raises:
            ValueError: `=` 없음, 경로 빔, 중간 경로가 값, `Load` 의 펼침 오류.
            FileNotFoundError, KeyError: `Load` 의 펼침 오류.
        """
        for _item in dotlist:
            _key, _sep, _raw = _item.partition("=")
            if not _sep or not _key:
                raise ValueError(f"{_item}: expected 'path=value'")
            _parts = _key.split(".")
            _node = self._meta
            for _part in _parts[:-1]:
                _node = _node.setdefault(_part, {})
                if not isinstance(_node, dict):
                    raise ValueError(f"{_key}: '{_part}' holds a value, not a mapping")
            _node[_parts[-1]] = _Expand(yaml.safe_load(_raw), Path.cwd(), frozenset())

    def Get(self, at: str = "", raw: bool = False) -> Any:
        """`at` 의 값에서 `${경로}` 를 푼 사본. 비면 meta 전체.

        값 전체가 참조 하나면 대상 그대로, 섞이면 글. 참조한 값 안의 참조도 풂. list 는 원소마다 - 순번 경로는 없음.

        Args:
            at: 경로. 비면 meta 전체.
            raw: 참조를 안 풀고 적힌 그대로의 사본.

        Raises:
            KeyError: `at` 이나 참조한 경로 없음.
            ValueError: 참조 순환.
        """
        if raw:
            return copy.deepcopy(self._At(at))
        def _Value(value: Any, stack: tuple[str, ...]) -> Any:
            if isinstance(value, dict):
                return {_k: _Value(_v, stack) for _k, _v in value.items()}
            if isinstance(value, list):
                return [_Value(_v, stack) for _v in value]
            if not isinstance(value, str) or "${" not in value:
                return value
            _whole = _REF.fullmatch(value)
            if _whole:
                return _Target(_whole.group(1).strip(), stack)
            return _REF.sub(lambda _m: str(_Target(_m.group(1).strip(), stack)), value)

        def _Target(path: str, stack: tuple[str, ...]) -> Any:
            if path in stack:
                raise ValueError(f"reference cycle: {' -> '.join((*stack, path))}")
            return _Value(self._At(path), (*stack, path))

        return _Value(self._At(at), (at,) if at else ())

    def Build(self, at: str, expected: type[C_Type]) -> C_Type:
        """`at` 의 설정 하나를 지음 - 참조를 풀고 `expected.From_dict`.

        클래스는 그 노드의 `config_type` - 따로 짓는 노드는 꼭 가짐.

        Args:
            at: 지을 노드의 경로. 비면 meta 전체.
            expected: 고른 클래스가 그 하위여야 하는 클래스.

        Raises:
            KeyError, ValueError: `Get` 그대로.
            ValueError: `config_type` 이 빔.
            KeyError: `config_type` 이 `CONFIGS` 에 없음.
            TypeError: dict 아님, 고른 클래스가 기대의 하위 아님, 모르는 field, field 값 타입이 다름.
        """
        _data = self.Get(at)
        _where = at or "<root>"
        if not isinstance(_data, dict):
            raise TypeError(f"{_where}: expected a mapping, got {type(_data).__name__}")
        if not _data.get("config_type"):
            raise ValueError(f"{_where}: config_type is empty")
        return expected.From_dict(_data, at)

    def _At(self, at: str) -> Any:
        """meta 의 `at` 값 - 참조 그대로. 비면 meta 전체.

        Raises:
            KeyError: 경로 없음.
        """
        _node: Any = self._meta
        for _part in at.split(".") if at else []:
            if not isinstance(_node, dict) or _part not in _node:
                raise KeyError(f"{at}: path not in meta")
            _node = _node[_part]
        return _node


def _Overlay(
    base: dict[str, Any], over: dict[str, Any], folder: Path,
    seen: frozenset[Path] = frozenset(),
) -> dict[str, Any]:
    """`over` 를 펼쳐 `base` 에 겹침 - dict 는 안쪽까지, 그 밖(펼친 `file@`, `config@` 포함)은 바꿈.

    Args:
        folder: `file@` 상대 경로의 기준.
        seen: 지금 펼치는 파일들 - 순환 확인.
    """
    for _key, _value in over.items():
        if isinstance(_value, dict):
            _node = base.get(_key)
            if not isinstance(_node, dict):
                _node = base[_key] = {}
            _Overlay(_node, _value, folder, seen)
        else:
            base[_key] = _Expand(_value, folder, seen)
    return base


def _Expand(value: Any, folder: Path, seen: frozenset[Path]) -> Any:
    """값 하나를 펼침 - dict, list 는 안쪽까지.

    `file@` 는 그 파일 내용(안쪽도 펼침), `config@` 는 `{config_type: 이름}`.
    """
    if isinstance(value, dict):
        return _Overlay({}, value, folder, seen)
    if isinstance(value, list):
        return [_Expand(_v, folder, seen) for _v in value]
    if not isinstance(value, str):
        return value

    if value.startswith(FILE_PREFIX):
        _path = (folder / value[len(FILE_PREFIX):]).resolve()
        if _path in seen:
            raise ValueError(f"{_path}: file reference cycle")
        if not _path.is_file():
            raise FileNotFoundError(f"{_path}: config file not found")
        _got = Read_from(_path)
        if _got.code != Code.OK:
            raise ValueError(f"{_path}: cannot read - {_got.code.name}, {_got.reason}")
        if not isinstance(_got.data, dict):
            raise ValueError(f"{_path}: not a mapping")
        return _Overlay({}, _got.data, _path.parent, seen | {_path})
    if value.startswith(CONFIG_PREFIX):
        _name = value[len(CONFIG_PREFIX):]
        CONFIGS.Get(_name)
        return {"config_type": _name}
    return value
