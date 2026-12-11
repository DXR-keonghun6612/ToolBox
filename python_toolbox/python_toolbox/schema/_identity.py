"""`Data_Schema` 의 정체성 - `Identity`, `Hash`, `Field_hashes`, `Diff`. `_type` 만 앎.

정체성은 field 이름 그대로, `__exclude_identity__` field 를 뺀 중첩 dict - `Digest` 가 글을 주면 그 글.
재는 꼴은 key 차례, 숫자 표기가 고정된 JSON 의 sha256. `Path` 는 글, 그 밖의 JSON 밖 값은 실패.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ._type import _Typed


class _Identified(_Typed):
    """정체성 - 같은 정체성이면 같은 hash."""

    def Digest(self) -> str | None:
        """정체성에 들어가는 글 - 내용이 같으면 같은 글. None 이면 field 를 따라 잼.

        field 로 잴 수 없는 값을 감싼 타입이 override.
        """
        return None

    def Identity(self) -> Any:
        """정체성 - `Diff` 에 넘길 남은 꼴."""
        _digest = self.Digest()
        return _digest if _digest is not None else self._Walk_identity()

    def Hash(self) -> str:
        """정체성(`Identity`)의 sha256 hex.

        Raises:
            TypeError: JSON 기본 값, `Path`, schema 밖의 값.
        """
        return _Measure(self.Identity())

    def Field_hashes(self) -> dict[str, str]:
        """field -> 그 field 정체성의 sha256 hex. `__exclude_identity__` field 는 뺌.

        Raises:
            TypeError: `Hash` 와 같음.
        """
        return {_k: _Measure(_v) for _k, _v in self._Walk_identity().items()}

    def Diff(self, saved: dict[str, Any], path: str = "") -> list[str]:
        """남은 정체성(`Identity` 를 다시 읽은 dict)과 다른 field 경로 목록.

        field hash 로 비교, schema field 는 그 `Diff` 로 내려감.
        남은 값에 있는 field 만 봄 - 나중에 더한 field 는 안 봄. 남은 값에 있는데 지금 없는 field 는 다름.

        Raises:
            TypeError: `Hash` 와 같음.
        """
        _hashes = self.Field_hashes()
        _skip = type(self).__exclude_identity__
        _out: list[str] = []
        for _k in sorted(saved, key=str):
            _same = _Measure(saved[_k]) == _hashes.get(_k)
            if _k in _skip or _same:
                continue
            _p = f"{path}.{_k}" if path else str(_k)
            _v = getattr(self, _k) if _k in _hashes else None
            _nested = isinstance(_v, _Identified) and isinstance(saved[_k], dict)
            _out += _v.Diff(saved[_k], _p) if _nested else [_p]
        return _out

    def _Walk_identity(self) -> dict[str, Any]:
        """field 마다의 정체성 - 안쪽 schema 는 그 `Identity`."""
        return self._Walk(type(self).__exclude_identity__, {}, _Identity_of)


def _Identity_of(value: _Typed) -> Any:
    """안쪽 schema 의 정체성 - 정체성이 없는 바탕이면 저장용 꼴."""
    return value.Identity() if isinstance(value, _Identified) else value.Serialize()


def _Measure(value: Any) -> str:
    """걸어 둔 값의 sha256 hex."""
    def _Digest(leaf: Any) -> str:
        if isinstance(leaf, Path):
            return str(leaf)
        _kind = type(leaf).__name__
        raise TypeError(f"{_kind}: cannot measure identity - wrap it in a Data_Schema with Digest")

    _text = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=_Digest)
    return hashlib.sha256(_text.encode("utf-8")).hexdigest()
