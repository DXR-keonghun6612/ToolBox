"""place - Qt 상자의 adapter 로 자식을 놓는 흐름. 상자마다 단순 인자와 `place`, `Section` 접기, 그 직후의 실패 갈래."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTabWidget, QToolButton, QWidget

from ui_toolbox.builder import Fill

_LABEL = {"class": "qt_QLabel"}
_SECTION = {"class": "Section", "items": {"text": _LABEL}}


def _fill(config: dict) -> QWidget:
    _w = QWidget()
    Fill(_w, config)
    return _w


#: 지은 root - 테스트 동안 살려 둠. 안 두면 Qt 객체가 지워짐
_KEPT: list[QWidget] = []


def _one(holder: dict, child: dict) -> QWidget:
    """root 세로 배치 아래 상자 하나, 그 안에 자식 하나. 상자를 돌려줌."""
    _KEPT.append(_fill({"class": "qt_QVBoxLayout", "items": {"box": {**holder, "items": {"child": child}}}}))
    return _KEPT[-1].items.box


def _bad(config: dict, error: type, step: str) -> None:
    with pytest.raises(error):
        _fill(config)
        pytest.fail(f"{step}: expected {error.__name__}")


def _bad_one(holder: dict, child: dict, error: type, step: str) -> None:
    _bad({"class": "qt_QVBoxLayout", "items": {"box": {**holder, "items": {"child": child}}}}, error, step)


def test_place_flow():
    # step : 세로 배치 - stretch, align
    _box = _one({"class": "qt_QVBoxLayout"}, {**_LABEL, "place": {"stretch": 2, "align": "top left"}})
    _lay = _box.layout()
    assert _lay.stretch(0) == 2, "box: stretch"
    assert _lay.itemAt(0).alignment() == Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, "box: align words"
    _bad_one({"class": "qt_QVBoxLayout"}, {**_LABEL, "place": {"align": "middle"}}, ValueError, "box: unknown word")
    _bad_one({"class": "qt_QVBoxLayout"}, {**_LABEL, "place": {"stretch": "2"}}, TypeError, "box: stretch type")
    _bad_one({"class": "qt_QVBoxLayout"}, {**_LABEL, "place": {"label": "x"}}, ValueError, "box: unknown key")

    # step : 줄 배치 - label 이 있으면 이름표 줄
    _form = _one({"class": "qt_QFormLayout"}, {**_LABEL, "place": {"label": "Name"}}).layout()
    assert _form.rowCount() == 1 and _form.labelForField(_form.itemAt(0, _form.ItemRole.FieldRole).widget()).text() == "Name", (
        "form: label row"
    )

    # step : 격자 배치 - row, col 은 반드시
    _grid = _one({"class": "qt_QGridLayout"}, {**_LABEL, "place": {"row": 1, "col": 2, "col_span": 2}}).layout()
    assert _grid.getItemPosition(0) == (1, 2, 1, 2), "grid: row, col, spans"
    _bad_one({"class": "qt_QGridLayout"}, {**_LABEL, "place": {"row": 0}}, ValueError, "grid: col missing")

    # step : 나눔 막대 - vertical, stretch
    _split = _one({"class": "qt_QSplitter", "args": {"vertical": True}}, {**_LABEL, "place": {"stretch": 3}})
    assert _split.orientation() == Qt.Orientation.Vertical, "splitter: vertical"
    assert _split.widget(0).sizePolicy().verticalStretch() == 3, "splitter: stretch"
    assert _one({"class": "qt_QSplitter"}, _LABEL).orientation() == Qt.Orientation.Horizontal, "splitter: default"
    _bad_one({"class": "qt_QSplitter", "args": {"vertical": "yes"}}, _LABEL, TypeError, "splitter: vertical type")

    # step : 탭 - tabs, 탭 글자, tooltip
    _tabs = _one({"class": "qt_QTabWidget", "args": {"tabs": "left"}}, {**_LABEL, "title": "A", "place": {"tooltip": "t"}})
    assert _tabs.tabPosition() == QTabWidget.TabPosition.West, "tabs: position"
    assert (_tabs.tabText(0), _tabs.tabToolTip(0)) == ("A", "t"), "tabs: title, tooltip"
    _bad_one({"class": "qt_QTabWidget", "args": {"tabs": "up"}}, _LABEL, ValueError, "tabs: unknown position")

    # step : 접기 - 세로 배치. 머리 줄 맨 앞에 버튼, 처음 접힘, 누르면 폄
    _sec = _one({"class": "qt_QVBoxLayout"}, {**_SECTION, "place": {"fold": True, "folded": True}}).items.child
    _button = _sec.findChild(QToolButton)
    assert _button is not None and _sec.is_folded() and _button.isChecked(), "box fold: button, folded at start"
    _button.click()
    assert not _sec.is_folded() and _button.arrowType() == Qt.ArrowType.DownArrow, "box fold: click opens"
    _bad_one({"class": "qt_QVBoxLayout"}, {**_LABEL, "place": {"fold": True}}, TypeError, "fold: not a Section")
    _bad_one({"class": "qt_QVBoxLayout"}, {**_SECTION, "place": {"folded": True}}, ValueError, "fold: folded alone")
    _bad_one({"class": "qt_QHBoxLayout"}, {**_SECTION, "place": {"fold": True}}, ValueError, "fold: horizontal box")
    _bad_one({"class": "qt_QVBoxLayout"}, {**_SECTION, "place": {"fold": "yes"}}, TypeError, "fold: type")

    # step : 접기 - 세로 splitter. 접으면 머리 줄 높이, 남는 몫은 형제, 펴면 되돌림
    _page = _fill({
        "class": "qt_QVBoxLayout",
        "items": {
            "split": {
                "class": "qt_QSplitter",
                "args": {"vertical": True},
                "items": {"top": _SECTION, "low": {**_SECTION, "place": {"fold": True}}},
            },
        },
    })
    _page.resize(200, 400)
    _page.show()
    _split = _page.items.split
    _low = _split.items.low
    _before = _split.sizes()
    _low.set_folded(True)
    _folded = _split.sizes()
    assert _folded[1] == _low.head_height(), "splitter fold: head height"
    assert _folded[0] == _before[0] + _before[1] - _low.head_height(), "splitter fold: spare to sibling"
    _low.set_folded(False)
    assert _split.sizes() == _before, "splitter unfold: back to the size before"

    # step : 놓이지 않는 node - root, link 의 place
    _bad({"class": "qt_QVBoxLayout", "place": {"stretch": 1}}, ValueError, "root: place")
    _bad({"class": "qt_QVBoxLayout", "link": {"p": {"class": "qt_QVBoxLayout", "place": {"stretch": 1}}}}, ValueError,
         "link: place")
