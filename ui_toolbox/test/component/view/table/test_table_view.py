"""table 보기 - 선택과 open, 여럿 선택, 행 바꾸기, 편집 알림, 머리글 정렬, 거르기 줄, 칸 폭, 칸 숨기기, 내용 맞춤, 메뉴,
CSV 파일 흐름.

`open` : table 설정에 붙으면 선택한 행이 바뀔 때 행 dict, 칸에 붙으면 그 칸 더블클릭에 그 칸 값.
"""

from __future__ import annotations

from unittest import mock

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog

from ui_toolbox.component.view.table._export import Column_pick
from ui_toolbox.component.view.table._view import Table_view

def _idle() -> None:
    """미뤄 둔 Qt 일을 다 돌림 - 내용 맞춤 뒤 비율 칸 맞추기."""
    for _ in range(5):
        QApplication.processEvents()


_COLS = [{"name": "key", "type": "str", "width": 1},
         {"name": "path", "type": "str", "open": "detail", "width": 3},
         {"name": "n", "type": "int", "editable": True}]


def test_table_view_flow(tmp_path):
    # 단계 : 짓기
    _v = Table_view(_COLS, open="summary")
    _v.set_rows([{"key": "b", "path": "/b.yaml", "n": 2, "doc": {"x": 1}}, {"key": "a", "path": "/a.yaml", "n": 1}])
    assert not _v._view.rootIsDecorated(), "build: no expand decoration"
    _open: list = []
    _sel: list = []
    _v.open_requested.connect(lambda r, p: _open.append((r, p)))
    _v.selected.connect(_sel.append)

    # 단계 : 선택 - selected, 행 open
    _v.select(1)
    assert _sel == [1] and _open[-1] == ("summary", _v.rows()[1]), "select: row dict to summary"
    assert _v.current() == 1 and _v.selection() == [1], "select: current, selection"

    # 단계 : 여럿 선택 - 코드가 선택, 알림을 끄면 신호 없음, 짚은 행은 첫 것
    _n = len(_sel)
    _v.select_rows([0, 1], notify=False)
    assert len(_sel) == _n and _v.selection() == [0, 1] and _v.current() == 0, "select rows: silent, current first"

    # 단계 : 행 바꾸기 - 선택은 원본 행을 따라감
    _v.update_rows({1: {"key": "a", "path": "/a.yaml", "n": 5}})
    assert _v.selection() == [0, 1] and _v.rows()[1]["n"] == 5, "update: selection kept"

    # 단계 : 편집 알림 - 사람이 바꾼 칸을 그대로 넘김
    _edits: list = []
    _v.edited.connect(lambda at, name, value: _edits.append((at, name, value)))
    _v._model.setData(_v._model.index(_v._model.shown(1), 2), 1)
    assert _edits == [(1, "n", 1)], "edited: relayed from model"

    # 단계 : 칸 더블클릭 - 칸 open, open 없는 칸은 안 냄
    _dbl: list = []
    _v.double_clicked.connect(lambda at, name: _dbl.append((at, name)))
    _model = _v._model
    _v._view.doubleClicked.emit(_model.index(_model.shown(0), 1))
    assert _open[-1] == ("detail", "/b.yaml") and _dbl[-1] == (0, "path"), "double click: cell value to detail"
    _n = len(_open)
    _v._view.doubleClicked.emit(_model.index(0, 2))
    assert len(_open) == _n, "double click: silent without open"

    # 단계 : 머리글 정렬, 거르기 줄, 초기화
    _v._on_header(2)
    assert [_v.rows()[_i]["key"] for _i in _v.shown_rows()] == ["a", "b"], "header: n ascending"
    _v._filter.setText("b.y")
    assert _v.shown_rows() == [0], "filter bar"
    _v.reset()
    assert _v.shown_rows() == [0, 1] and _v._filter.text() == "", "reset: source order"

    # 단계 : 칸 폭 - 선언 비율, 표 폭에 맞춤, 자투리는 마지막 칸
    _v.resize(600, 300)
    _v.show()
    _widths = [_v._view.columnWidth(_c) for _c in range(3)]
    assert sum(_widths) == _v._view.viewport().width(), f"width: sum fits the view {_widths}"
    assert _widths[1] > _widths[0] * 2, f"width: ratio 1 : 3 kept {_widths}"

    # 단계 : 칸 숨기기 - 보이는 칸이 표 폭을 나눔, 다시 보이면 비율이 남음
    _v.set_hidden({"path"})
    _shown = [_v._view.columnWidth(_c) for _c in (0, 2)]
    assert _v._view.isColumnHidden(1) and sum(_shown) == _v._view.viewport().width(), f"hide: rest fit {_shown}"
    _v.set_hidden(set())
    _widths = [_v._view.columnWidth(_c) for _c in range(3)]
    assert sum(_widths) == _v._view.viewport().width() and _widths[1] > _widths[0], f"unhide: fit again {_widths}"
    _v.hide()

    # 단계 : 내용 맞춤 - 재는 행은 보이는 차례의 앞 `fit_rows` 개, 걸러진 행은 안 잼, 비율 칸이 나머지
    _rows = [{"n": 1, "memo": "a"}, {"n": 2, "memo": "b"}, {"n": 123456789012, "memo": "c"}]
    _cols = [{"name": "n", "type": "int", "width": "content", "format": ","}, {"name": "memo", "type": "str", "width": 1}]
    _widths = {}
    for _fit in (2, -1):
        _c = Table_view(_cols, fit_rows=_fit)
        _c.set_rows(_rows)
        _c.resize(600, 300)
        _c.show()
        _idle()
        _widths[_fit] = _c._view.columnWidth(0)
        assert _widths[_fit] + _c._view.columnWidth(1) == _c._view.viewport().width(), f"content: rest to ratio ({_fit})"
        if _fit == -1:
            _c._filter.setText("a")
            _idle()                                     # 비율 칸은 머리글이 다시 잰 뒤에 맞춤
            assert _c._view.columnWidth(0) < _widths[-1], "content: filtered row not measured"
            assert _c._view.columnWidth(0) + _c._view.columnWidth(1) == _c._view.viewport().width(), \
                "content: refit after filter"
        _c.hide()
    assert _widths[2] < _widths[-1], f"content: fit_rows samples the first rows {_widths}"

    # 실패 갈래 : 내용 맞춤 - fit_rows 는 -1 이상 정수
    with pytest.raises(ValueError):
        Table_view(_cols, fit_rows=-2)
    with pytest.raises(TypeError):
        Table_view(_cols, fit_rows=1.5)

    # 실패 갈래 : 칸 숨기기 - 없는 칸, 전부
    with pytest.raises(KeyError):
        _v.set_hidden({"nothing"})
    with pytest.raises(ValueError):
        _v.set_hidden({"key", "path", "n"})

    # 단계 : CSV - 머리글은 칸 이름, 값은 보이는 글자, BOM, 칸은 보이는 칸 또는 정한 칸
    _path = tmp_path / "t.csv"
    assert _v.write_csv(_path) == 2, "CSV: row count"
    assert _path.read_text(encoding="utf-8-sig").splitlines() == ["key,path,n", "b,/b.yaml,2", "a,/a.yaml,1"], "CSV: content"
    assert _path.read_bytes().startswith(b"\xef\xbb\xbf"), "CSV: BOM"
    _v.write_csv(_path, [1], ["n", "key"])
    assert _path.read_text(encoding="utf-8-sig").splitlines() == ["key,n", "a,1"], "CSV: named columns in table order"
    _v.set_hidden({"path"})
    _v.write_csv(_path, [1])
    assert _path.read_text(encoding="utf-8-sig").splitlines() == ["key,n", "a,1"], "CSV: shown columns by default"
    _v.set_hidden(set())

    # 단계 : 메뉴 - 글자가 행 수를 따름, 항목은 소비처가 뺌
    _v.select(0)
    _v.menu.aboutToShow.emit()
    assert _v.export_action.text().endswith("1 행") and _v.export_action.isEnabled(), "menu: export text follows rows"
    _v.menu.removeAction(_v.export_action)
    assert _v.menu.actions() == [], "menu: consumer removes items"

    # 단계 : 칸 선택 - 처음엔 다, 하나도 없으면 확인 꺼짐, 선택한 칸으로 씀
    _pick = Column_pick(["key", "path", "n"], 2, _v)
    assert _pick.names() == ["key", "path", "n"] and _pick._ok.isEnabled(), "pick: all checked"
    for _b in _pick._boxes:
        _b.setChecked(False)
    assert not _pick._ok.isEnabled(), "pick: ok off without columns"
    _pick._boxes[2].setChecked(True)
    _out = tmp_path / "picked.csv"
    with mock.patch.object(Column_pick, "exec", return_value=1), \
            mock.patch.object(Column_pick, "names", return_value=["n"]), \
            mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(_out), "")):
        _v._on_export()
    assert _out.read_text(encoding="utf-8-sig").splitlines() == ["n", "2"], "export: chosen column, selected row"

    # 실패 갈래 : 없는 칸
    with pytest.raises(KeyError):
        _v.write_csv(_path, None, ["nothing"])
