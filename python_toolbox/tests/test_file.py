"""파일 읽기, 쓰기 - 형식별 쓰고 읽기, 실패는 결과 코드, 쓰기는 tmp 를 거쳐 이름 바꿈.

자원 파일 없음 - 케이스마다 `tmp_path` 에 쓰고 읽음.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from python_toolbox.constant import Code
from python_toolbox.file import File_Code, Read_from, Write_to


def test_file(tmp_path: Path) -> None:
    # step : write and read back each format - OK, no tmp left
    _cases = {
        "a.json": {"name": "x", "items": [1, 2]},
        "a.yaml": {"name": "x", "items": [1, 2]},
        "a.txt": ["line 1", "line 2"],
        "a.csv": [{"k": "1", "v": "a"}, {"k": "2", "v": "b"}],
    }
    for _name, _data in _cases.items():
        _path = tmp_path / "sub" / _name
        assert Write_to(_path, _data).code is Code.OK, f"round trip: write {_name}"
        _got = Read_from(_path)
        assert _got.code is Code.OK, f"round trip: read {_name} -> {_got}"
        assert _got.data == _data, f"round trip: same data {_name} -> {_got.data}"
    assert not list(tmp_path.rglob("*.tmp")), "round trip: no tmp left"

    # step : result is not a tuple - old `ok, data = Read_from(...)` breaks
    with pytest.raises(TypeError):
        _ok, _data = Read_from(tmp_path / "sub" / "a.json")  # type: ignore[misc]

    # step : missing file -> NOT_FOUND, no data
    _got = Read_from(tmp_path / "none.yaml")
    assert _got.code is File_Code.NOT_FOUND, f"missing: {_got}"
    assert _got.data is None, "missing: no data"

    # step : broken content -> PARSE, reason has the position
    _bad = tmp_path / "bad.json"
    _bad.write_text("{x", encoding="UTF-8")
    _got = Read_from(_bad)
    assert _got.code is File_Code.PARSE, f"parse: {_got}"
    assert "line 1" in _got.reason, f"parse: position in the reason {_got.reason}"

    # step : value the format cannot hold -> UNSERIALIZABLE, old file kept, no tmp
    _keep = tmp_path / "sub" / "a.json"
    _got = Write_to(_keep, {"x": object()})
    assert _got.code is File_Code.UNSERIALIZABLE, f"unserializable: {_got}"
    assert Read_from(_keep).data == _cases["a.json"], "unserializable: old file kept"
    assert not list(tmp_path.rglob("*.tmp")), "unserializable: tmp removed"

    # step : no write permission -> PERMISSION
    if os.geteuid() != 0:  # root 는 권한을 안 봄
        _locked = tmp_path / "locked"
        _locked.mkdir()
        _locked.chmod(0o500)
        try:
            _got = Write_to(_locked / "a.yaml", {"a": 1})
            assert _got.code is File_Code.PERMISSION, f"permission: {_got}"
        finally:
            _locked.chmod(0o700)

    # step : exception outside the table is raised, tmp removed
    with pytest.raises(AttributeError):
        Write_to(tmp_path / "rows.csv", ["not a dict"])
    assert not (tmp_path / "rows.csv.tmp").exists(), "raised: tmp removed"
    assert not (tmp_path / "rows.csv").exists(), "raised: no file written"

    # step : unsupported extension -> ValueError
    with pytest.raises(ValueError, match="unsupported file extension"):
        Read_from(tmp_path / "a.bin")
