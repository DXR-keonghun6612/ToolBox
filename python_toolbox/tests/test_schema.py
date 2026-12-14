"""타입이 있는 값 - 칸 타입 읽기와 검사, 저장용 dict 와 거꾸로 짓기, 일부 칸, 정체성(hash, 칸 hash, Diff), 값을 감싼 타입의 Digest,
폴더에 쓰고 채우기(작은 칸은 문서 하나, 값 칸은 그 값의 Save).

입력 파일 없음. schema 는 test 안의 선언. 폴더 꼴은 `tmp_path` 아래.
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
    """값을 감싼 타입 - 내용의 digest 로 잼, 파일 하나로 씀."""

    SUFFIX: ClassVar[str] = ".bin"

    blob: Any = None

    def Digest(self) -> str | None:
        return hashlib.sha256(self.blob.data).hexdigest()

    def Save(self, path: Path, names: Any = None) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.blob.data)

    def Load(self, path: Path) -> None:
        self.blob = _Blob(path.read_bytes())


@dataclass
class _Stage(Data_Schema):
    """폴더 꼴 - 작은 칸, 값 칸, 안쪽 schema 칸."""

    count: int = 0
    label: str = ""
    mesh: _Array = field(default_factory=lambda: _Array(_Blob(b"")))
    part: _Part = field(default_factory=lambda: _Part())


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


def test_schema(tmp_path: Path) -> None:
    _doc = _Doc(part=_Part(3), parts=[_Part(4)], named={"k": _Part(5, "t")}, values={"a": 1})

    # step : field types - `X | None` stripped with its flag, check takes int for float and refuses wrong types
    assert _Part.Fields() == {"width": (int, False), "tag": (str, True)}, f"fields: {_Part.Fields()}"
    _Doc(lr=1).Check()
    with pytest.raises(TypeError, match="depth"):
        _Doc(depth="2").Check()  # type: ignore[arg-type]
    for _name, _wrong in (("parts", {"a": 1}), ("named", [1]), ("values", "x")):
        with pytest.raises(TypeError, match=_name):
            _Doc(**{_name: _wrong}).Check()
            pytest.fail(f"field types: container {_name} takes only its own kind")

    # step : serialize - custom key out, nested walked, only named fields on request
    _out = _doc.Serialize()
    assert _out["class"] == "x", f"serialize: custom key out {_out}"
    assert "cls" not in _out, f"serialize: field name not out {_out}"
    assert _out["parts"] == [{"width": 4, "tag": None}], f"serialize: nested walked {_out}"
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
    assert (_new.cls, _new.part, _new.depth) == ("y", _Part(9), 2), f"replace: given fields built by type {_new}"
    assert _doc.cls == "x", "replace: original untouched"

    # step : identity - excluded field ignored, Path measured as text, unknown value refused
    assert _doc.Hash() == _doc.Replace({"note": "n"}).Hash(), "hash: excluded field ignored"
    _set = _Doc(values={"s": {"b", "a", "c"}}).Identity()["values"]["s"]
    assert _set == ["a", "b", "c"], "identity: set sorted"
    assert _doc.Hash() != _doc.Replace({"depth": 3}).Hash(), "hash: field counts"
    _fields = {"cls", "depth", "lr", "part", "parts", "named", "values", "where"}
    assert set(_doc.Field_hashes()) == _fields, "field hashes: excluded field out"
    with pytest.raises(TypeError, match="_Blob"):
        _Doc(values={"a": _Blob(b"1")}).Hash()

    # step : wrapped value - its Digest stands for its content
    _one = _Doc(values={"x": _Array(_Blob(b"1"))}).Hash()
    _same = _Doc(values={"x": _Array(_Blob(b"1"))}).Hash()
    _other = _Doc(values={"x": _Array(_Blob(b"2"))}).Hash()
    assert _one == _same, "digest: same content, same hash"
    assert _one != _other, "digest: other content, other hash"

    # step : diff - by field hash, into schema fields, a plain dict field as a whole, later fields not compared
    _saved = _doc.Identity()
    assert _doc.Replace({"note": "n"}).Diff(_saved) == [], "diff: excluded field"
    _saved["part"]["width"] = 0
    _saved["values"]["a"] = 2
    _saved["gone"] = 1
    del _saved["depth"]
    assert _doc.Replace({"depth": 7}).Diff(_saved) == ["gone", "part.width", "values"], "diff: differing paths"

    # step : save to a folder - small fields in one document, a value field by its own Save,
    #        a schema field as a sub folder
    _at = tmp_path / "state" / "P1"
    _Stage(3, "a", _Array(_Blob(b"m1")), _Part(7)).Save(_at)
    assert sorted(_p.name for _p in _at.iterdir()) == ["data.json", "mesh.bin", "part"], "save: folder layout"

    # step : load fills a default object - what is there replaces, the rest stays
    _got = _Stage()
    _got.Load(_at)
    _filled = (_got.count, _got.label, _got.mesh.blob.data, _got.part)
    assert _filled == (3, "a", b"m1", _Part(7)), "load: filled"
    _empty = _Stage(label="kept")
    _empty.Load(tmp_path / "none")
    _kept = (_empty.count, _empty.label, _empty.mesh.blob.data)
    assert _kept == (0, "kept", b""), "load: nothing there, nothing changed"

    # step : save only named fields - others on disk stay
    _Stage(9, "b", _Array(_Blob(b"m2"))).Save(_at, ["count"])
    _got = _Stage()
    _got.Load(_at)
    assert (_got.count, _got.label, _got.mesh.blob.data) == (9, "a", b"m1"), "save names: only count changed"

    # step : a broken document fails, not silently empty
    (_at / "data.json").write_text("{", encoding="UTF-8")
    with pytest.raises(ValueError, match="PARSE"):
        _Stage().Load(_at)
