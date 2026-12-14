"""place - Qt 상자의 adapter 로 자식을 놓는 흐름. 상자마다 단순 인자와 `place`, `Section` 접기, 그 직후의 실패 갈래.

입력 `tests/resource/builder/place.yaml` : 경우 - key 가 경우 이름, 값이 root node. 대개 root 세로 배치 아래 상자 `box`, 그 안에
자식 `child`. 접기 splitter 는 `split` 아래 `top`, `low`(접기) Section.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTabWidget, QToolButton, QWidget
from python_toolbox.config import Config_Space

from ui_toolbox.builder import Fill, Node
from ui_toolbox.frame._popup import Popup

_RESOURCE = Path(__file__).parents[1] / "resource" / "builder"

#: 지은 root - 테스트 동안 살려 둠. 안 두면 Qt 객체가 지워짐
_KEPT: list[QWidget] = []


def _page(case: str) -> QWidget:
    """`place.yaml` 의 경우 하나를 읽어(소비처와 같은 길) 빈 Popup 에 채움."""
    _space = Config_Space()
    _space.Load(_RESOURCE / "place.yaml")
    _w = Popup()
    Fill(_w, Node.From_dict(_space.Get(case)))
    _KEPT.append(_w)
    return _w


def _box(case: str) -> QWidget:
    return _page(case).items.box


def _bad(case: str, error: type) -> None:
    with pytest.raises(error):
        _page(case)
        pytest.fail(f"{case}: expected {error.__name__}")


def test_place_flow():
    # step : 세로 배치 - stretch, align
    _lay = _box("box").layout()
    assert _lay.stretch(0) == 2, "box: stretch"
    assert _lay.itemAt(0).alignment() == Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, "box: align words"
    _bad("box_unknown_word", ValueError)
    _bad("box_stretch_type", TypeError)
    _bad("box_unknown_key", ValueError)

    # step : 줄 배치 - label 이 있으면 이름표 줄
    _form = _box("form").layout()
    assert _form.rowCount() == 1 and _form.labelForField(_form.itemAt(0, _form.ItemRole.FieldRole).widget()).text() == "Name", (
        "form: label row"
    )

    # step : 격자 배치 - row, col 은 반드시
    assert _box("grid").layout().getItemPosition(0) == (1, 2, 1, 2), "grid: row, col, spans"
    _bad("grid_col_missing", ValueError)

    # step : 나눔 막대 - vertical, stretch
    _split = _box("splitter")
    assert _split.orientation() == Qt.Orientation.Vertical, "splitter: vertical"
    assert _split.widget(0).sizePolicy().verticalStretch() == 3, "splitter: stretch"
    assert _box("splitter_default").orientation() == Qt.Orientation.Horizontal, "splitter: default"
    _bad("splitter_vertical_type", TypeError)

    # step : 탭 - tabs, 탭 글자, tooltip
    _tabs = _box("tabs")
    assert _tabs.tabPosition() == QTabWidget.TabPosition.West, "tabs: position"
    assert (_tabs.tabText(0), _tabs.tabToolTip(0)) == ("A", "t"), "tabs: title, tooltip"
    _bad("tabs_unknown_position", ValueError)

    # step : 접기 - 세로 배치. 머리 줄 맨 앞에 버튼, 처음 접힘, 누르면 폄
    _sec = _box("fold").items.child
    _button = _sec.findChild(QToolButton)
    assert _button is not None and _sec.Is_folded() and _button.isChecked(), "box fold: button, folded at start"
    _button.click()
    assert not _sec.Is_folded() and _button.arrowType() == Qt.ArrowType.DownArrow, "box fold: click opens"
    _bad("fold_not_section", TypeError)
    _bad("fold_folded_alone", ValueError)
    _bad("fold_horizontal", ValueError)
    _bad("fold_type", TypeError)

    # step : 접기 - 세로 splitter. 접으면 머리 줄 높이, 남는 몫은 형제, 펴면 되돌림
    _page_ = _page("split_fold")
    _page_.resize(200, 400)
    _page_.show()
    _split = _page_.items.split
    _low = _split.items.low
    _before = _split.sizes()
    _low.Set_folded(True)
    _folded = _split.sizes()
    assert _folded[1] == _low.Head_height(), "splitter fold: head height"
    assert _folded[0] == _before[0] + _before[1] - _low.Head_height(), "splitter fold: spare to sibling"
    _low.Set_folded(False)
    assert _split.sizes() == _before, "splitter unfold: back to the size before"

    # step : 놓이지 않는 node - root, link 의 place
    _bad("root_place", ValueError)
    _bad("link_place", ValueError)
