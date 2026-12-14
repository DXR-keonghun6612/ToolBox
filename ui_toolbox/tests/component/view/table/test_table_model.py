"""table model - 행 넣기, 붙이기, 거르기, 정렬 사슬, 편집, 편집 알림, CSV 줄, 몇 행만 바꾸기, 보이는 꼴 흐름.

행은 dict 통째로 듦 - 칸 선언에 없는 키는 안 보일 뿐. 정렬, 거르기는 보이는 순서만 바꿈.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPersistentModelIndex, Qt

from ui_toolbox.component.view.table._model import Pattern, Table_Model

_COLS = [{"name": "k", "type": "str"},
         {"name": "n", "type": "float", "editable": True},
         {"name": "on", "type": "bool", "editable": True}]


def _shown(m: Table_Model) -> list[str]:
    """보이는 차례의 `k`."""
    return [m.Row(m.Source(_i))["k"] for _i in range(m.rowCount())]


def test_table_model_flow():
    # 단계 : 행 넣기 - 통째로 듦, 원본 차례
    _m = Table_Model(_COLS)
    _m.Set_rows([{"k": "b", "n": 2.0, "on": True, "extra": 1}, {"k": "a", "n": None}, {"k": "c", "n": 1}])
    assert _shown(_m) == ["b", "a", "c"] and _m.Row(0)["extra"] == 1, "set: source order, keeps undeclared keys"

    # 실패 갈래 : 값이 칸 타입과 어긋남
    with pytest.raises(TypeError):
        _m.Set_rows([{"k": 3}])
    assert _shown(_m) == ["b", "a", "c"], "set failure: previous rows kept"

    # 단계 : 정렬 - 오름, 내림, 없음 돌리기. None 은 방향과 상관없이 뒤
    _m.Cycle(1)
    assert _shown(_m) == ["c", "b", "a"] and _m.headerData(1, Qt.Orientation.Horizontal) == "n ▲", "sort: ascending"
    _m.Cycle(1)
    assert _shown(_m) == ["b", "c", "a"], "sort: descending - None last"
    _m.Cycle(1)
    assert _shown(_m) == ["b", "a", "c"] and _m.headerData(1, Qt.Orientation.Horizontal) == "n", "sort: none"

    # 단계 : 정렬 사슬 - 다른 칸을 둔 채 더함, 번호 표시
    _m.Set_rows([{"k": "b", "n": 1.0}, {"k": "a", "n": 1.0}, {"k": "c", "n": 0.0}])
    _m.Cycle(1)
    _m.Cycle(0, keep=True)
    assert _shown(_m) == ["c", "a", "b"], "chain: n then k"
    assert _m.headerData(0, Qt.Orientation.Horizontal) == "k ▲2", "chain: rank shown"
    _m.sort(-1)

    # 단계 : 붙이기 - 정렬이 서 있으면 그 자리로
    _m.Cycle(1)
    _m.Extend([{"k": "d", "n": 0.5}])
    assert _shown(_m) == ["c", "d", "b", "a"], "extend: sorted position"
    _m.sort(-1)

    # 단계 : 거르기 - 부분 일치, 대소문자 무시, * ? 는 자리표, 정규식 글자는 글자
    _m.Filter("D")
    assert _shown(_m) == ["d"], "filter: case-insensitive"
    _m.Filter("0.?")
    assert set(_shown(_m)) == {"c", "d"}, "filter: ? is one char"
    _m.Filter("")
    assert Pattern("a.c").search("abc") is None, "filter: regex chars are literal"

    # 단계 : 편집 - 칸 타입으로 넘김, 검사, bool 은 체크
    _i = _m.index(_m.Shown(3), 1)
    assert _m.data(_i, Qt.ItemDataRole.EditRole) == 0.5, "edit: value"
    assert _m.setData(_i, 9.0) and _m.Row(3)["n"] == 9.0, "edit: changed"
    with pytest.raises(TypeError):
        _m.setData(_i, "x")
    _m.Set_rows([{"k": "a", "n": 1, "on": False}, {"k": "b", "n": None, "on": None}])
    assert _m.data(_m.index(0, 1), Qt.ItemDataRole.EditRole) == 1.0, "edit: int in a float column becomes float"
    _check = _m.index(0, 2)
    assert _m.flags(_check) & Qt.ItemFlag.ItemIsUserCheckable, "check: editable column"
    assert _m.setData(_check, Qt.CheckState.Checked.value, Qt.ItemDataRole.CheckStateRole) and _m.Row(0)["on"] is True, \
        "check: changed"
    assert not _m.flags(_m.index(1, 2)) & Qt.ItemFlag.ItemIsUserCheckable, "check: none for None"
    assert not _m.flags(_m.index(0, 0)) & Qt.ItemFlag.ItemIsEditable, "edit: off by default"

    # 단계 : 편집 알림 - 사람이 바꾼 칸만 `edited`, 같은 값은 안 냄
    _edits: list = []
    _m.edited.connect(lambda at, name, value: _edits.append((at, name, value)))
    _m.setData(_m.index(0, 1), 3.0)
    _m.setData(_m.index(0, 1), 3.0)
    assert _edits == [(0, "n", 3.0)], "edited: source row, name, value once"

    # 단계 : CSV 줄 - 머리글은 칸 이름, 값은 보이는 글자
    assert _m.Titles() == ["k", "n", "on"] and _m.Line(1) == ["b", "", ""], "CSV line"

    # 단계 : 몇 행만 바꾸기 - 정렬 자리로 옮기고, 붙잡은 자리(선택)는 원본 행을 따라감
    _m.Set_rows([{"k": "a", "n": 1.0}, {"k": "b", "n": 2.0}, {"k": "c", "n": 3.0}])
    _m.Cycle(1)
    _held = QPersistentModelIndex(_m.index(_m.Shown(0), 0))
    _m.Update_rows({0: {"k": "a", "n": 9.0}})
    assert _shown(_m) == ["b", "c", "a"], "update: sorted position"
    assert _m.Source(_held.row()) == 0, "update: held index follows the source row"

    # 실패 갈래 : 몇 행만 바꾸기 - 하나라도 어긋나면 하나도 안 바꿈, 없는 자리
    with pytest.raises(TypeError):
        _m.Update_rows({1: {"k": "b", "n": 5.0}, 2: {"k": 3}})
    assert _m.Row(1)["n"] == 2.0, "update failure: nothing changed"
    with pytest.raises(IndexError):
        _m.Update_rows({7: {"k": "x"}})

    # 단계 : 보이는 꼴 - 수 칸 오른쪽 맞춤, color 칸은 배경만
    _c = Table_Model([{"name": "c", "type": "color"}, {"name": "n", "type": "int"}])
    _c.Set_rows([{"c": (1.0, 0.0, 0.0), "n": 1}])
    assert _c.data(_c.index(0, 0), Qt.ItemDataRole.BackgroundRole).red() == 255, "color: background"
    assert _c.data(_c.index(0, 0)) is None, "color: no text"
    assert _c.data(_c.index(0, 1), Qt.ItemDataRole.TextAlignmentRole) & Qt.AlignmentFlag.AlignRight, "number: right"
