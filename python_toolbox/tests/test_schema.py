"""타입이 있는 값 - 칸 타입 읽기와 검사, 저장용 dict 와 거꾸로 짓기, 일부 칸, 정체성(hash, 칸 hash, Diff), 값을 감싼 타입의 Digest.

입력 파일 없음. schema 는 test 안의 선언.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

import pytest

from python_toolbox.schema import Data_Schema


class _Blob:
    """JSON 으로 못 재는 값 - 감싸지 않으면 정체성에서 실패."""

    def __init__(self, data: bytes) -> None:
        self.data = data


@dataclass
class _Array(Data_Schema):
    """값을 감싼 타입 - 내용의 digest 로 잼."""

    blob: Any = None

    def Digest(self) -> str | None:
        return hashlib.sha256(self.blob.data).hexdigest()


@dataclass
class _Part(Data_Schema):
    width: int = 1
    tag: str | None = None


@dataclass
class _Doc(Data_Schema):
    cls: str = "x"
    depth: int = 2
    lr: float = 0.5
    part: _Part = field(default_factory=_Part)
    parts: list[_Part] = field(default_factory=list)
    named: dict[str, _Part] = field(default_factory=dict)
    values: dict[str, Any] = field(default_factory=dict)
    where: Path = Path("a")
    note: str = ""

    __custom_keys__: ClassVar[dict[str, str]] = {"cls": "class"}
    __exclude_identity__: ClassVar[set[str]] = {"note"}


def test_schema() -> None:
    _doc = _Doc(part=_Part(3), parts=[_Part(4)], named={"k": _Part(5, "t")}, values={"a": 1})

    # step : field types - `X | None` stripped with its flag, check takes int for float and refuses wrong types
    assert _Part.Fields() == {"width": (int, False), "tag": (str, True)}, f"fields: {_Part.Fields()}"
    _Doc(lr=1).Check()
    with pytest.raises(TypeError, match="depth"):
        _Doc(depth="2").Check()  # type: ignore[arg-type]

    # step : serialize - custom key out, nested walked, only named fields on request
    _out = _doc.Serialize()
    assert _out["class"] == "x" and "cls" not in _out and _out["parts"] == [{"width": 4, "tag": None}], f"serialize: {_out}"
    assert _doc.Serialize(["cls", "depth"]) == {"class": "x", "depth": 2}, "serialize: named fields only"
    with pytest.raises(KeyError):
        _doc.Serialize(["nope"])

    # step : from_dict is the reverse - custom key in, nested list and dict built as schema
    _back = _Doc.From_dict(_out)
    assert _back == _doc, f"from_dict: round trip {_back}"
    with pytest.raises(TypeError, match="parts\\[0\\]"):
        _Doc.From_dict({"parts": [{"width": 1, "bad": 0}]})
    with pytest.raises(TypeError, match="expected a mapping"):
        _Doc.From_dict([1])

    # step : replace - only given fields, built by type, original untouched
    _new = _doc.Replace({"class": "y", "part": {"width": 9}})
    assert (_new.cls, _new.part, _new.depth) == ("y", _Part(9), 2) and _doc.cls == "x", f"replace: {_new}"

    # step : identity - excluded field ignored, Path measured as text, unknown value refused
    assert _doc.Hash() == _doc.Replace({"note": "n"}).Hash(), "hash: excluded field ignored"
    assert _Doc(values={"s": {"b", "a", "c"}}).Identity()["values"]["s"] == ["a", "b", "c"], "identity: set sorted"
    assert _doc.Hash() != _doc.Replace({"depth": 3}).Hash(), "hash: field counts"
    assert set(_doc.Field_hashes()) == {"cls", "depth", "lr", "part", "parts", "named", "values", "where"}, "field hashes"
    with pytest.raises(TypeError, match="_Blob"):
        _Doc(values={"a": _Blob(b"1")}).Hash()

    # step : wrapped value - its Digest stands for its content
    _a, _b = _Doc(values={"x": _Array(_Blob(b"1"))}), _Doc(values={"x": _Array(_Blob(b"2"))})
    assert _a.Hash() != _b.Hash() and _a.Hash() == _Doc(values={"x": _Array(_Blob(b"1"))}).Hash(), "digest: content"

    # step : diff - by field hash, into schema fields, a plain dict field as a whole, later fields not compared
    _saved = _doc.Identity()
    assert _doc.Replace({"note": "n"}).Diff(_saved) == [], "diff: excluded field"
    _saved["part"]["width"] = 0
    _saved["values"]["a"] = 2
    _saved["gone"] = 1
    del _saved["depth"]
    assert _doc.Replace({"depth": 7}).Diff(_saved) == ["gone", "part.width", "values"], "diff: differing paths"

    # step : save and load are templates - a type that writes files overrides them
    with pytest.raises(NotImplementedError):
        _Part().Save(Path("x"))
    with pytest.raises(NotImplementedError):
        _Part.Load(Path("x"))
