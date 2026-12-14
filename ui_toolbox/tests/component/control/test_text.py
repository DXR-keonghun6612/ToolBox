"""글자 control - 비면 None, 목록 가르기, 경로 갈래와 대화상자 시작 폴더 흐름.

시작 폴더 : 대화상자는 마지막 경로의 폴더에서 열림 - state. 경로가 파일이면 그 폴더, 디렉터리면 그 자리.
"""

from __future__ import annotations

import os
from unittest import mock

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from ui_toolbox.component.control._text import List_Text, Path_Text, Paths_Text, Str_Text


def test_text_flow(tmp_path):
    # 단계 : 입력을 마칠 때만 냄 - 치는 동안, 글자가 그대로인 마침은 안 냄
    _s = Str_Text("a")
    _got: list = []
    _s.value_changed.connect(_got.append)
    QTest.keyClicks(_s, "bc")
    assert _got == [], "Str_Text: silent while typing"
    QTest.keyClick(_s, Qt.Key.Key_Return)
    QTest.keyClick(_s, Qt.Key.Key_Return)
    assert _got == ["abc"], f"Str_Text: once on finish, not when unchanged - {_got}"

    # 단계 : 비면 None
    _s.selectAll()
    QTest.keyClick(_s, Qt.Key.Key_Delete)
    QTest.keyClick(_s, Qt.Key.Key_Return)
    assert _s.Value() is None and _got[-1] is None, "Str_Text: empty -> None"
    _s.Set_value(None)
    assert _s.text() == "", "Str_Text: None -> empty field"

    # 단계 : 목록 - 구분자로 가르고 빈 조각은 버림
    _l = List_Text(None, separator=";")
    assert _l.Value() is None, "List_Text: empty -> None"
    _l.setText("a; ;b;")
    assert _l.Value() == ["a", "b"], "List_Text: drops empty pieces"
    _l.Set_value(["x", "y"])
    assert _l.text() == "x; y", "List_Text: joined by separator"

    # 실패 갈래 : 경로 갈래
    with pytest.raises(ValueError):
        Path_Text(mode="save")

    # 단계 : 경로 - 시작 폴더는 기본값에서
    _dir = tmp_path / "d"
    _dir.mkdir()
    _file = _dir / "a.yaml"
    _file.write_text("")
    _p = Path_Text(str(_file), mode="file")
    assert _p._start == str(_dir), "start dir: folder of a default file"

    # 단계 : 경로 - 고르면 시작 폴더가 따라감
    with mock.patch.object(QFileDialog, "getOpenFileName", return_value=("/etc/hosts", "")) as _dlg:
        _p._browse()
    assert _dlg.call_args.args[2] == str(_dir), "start dir: dialog opens at the last folder"
    assert _p._start == "/etc", "start dir: folder of the picked path"

    # 단계 : 경로 - 같은 글자면 안 냄
    _got: list = []
    _p.value_changed.connect(_got.append)
    _p._commit()
    assert _got == [], "path: silent when text unchanged"

    # 단계 : 디렉터리 갈래 - 비면 None, 디렉터리는 그 자리가 시작 폴더
    _d = Path_Text(None, mode="dir")
    assert _d.Value() is None, "dir: empty -> None"
    _d.Set_value(str(_dir))
    assert _d._start == str(_dir), "start dir: a directory itself"

    # 단계 : 파일 여럿 - os.pathsep 으로 이음, 첫 경로가 시작 폴더
    _ps = Paths_Text([str(_file), "/x/b.png"])
    assert _ps.Value() == [str(_file), "/x/b.png"] and os.pathsep in _ps._edit.text(), "files: joined"
    assert _ps._start == str(_dir), "files: folder of the first path"
    _ps.Set_value(None)
    assert _ps.Value() is None, "files: None"
