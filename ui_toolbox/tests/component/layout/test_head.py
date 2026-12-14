"""head - 제목, 구분선, 오른쪽 자식. config 로 짓기, QSS 로 선 꾸미기.

입력 `tests/resource/component/head.yaml` : `box` 아래 `head`(Head, 굵은 선, 오른쪽 `run`), root style 의 선 굵기.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QPushButton
from python_toolbox.config import Config_Space

from ui_toolbox.builder import Fill, Node
from ui_toolbox.component.layout._head import Head
from ui_toolbox.component.layout._line import Line
from ui_toolbox.frame._popup import Popup

_RESOURCE = Path(__file__).parents[2] / "resource" / "component" / "head.yaml"


def test_head_flow():
    # step : 짓기 - 제목, 선 종류, 차례
    _head = Head("Tools", line="dash")
    assert _head.Title() == "Tools", "build: title"
    _line = _head.findChild(Line)
    assert _line.kind == "dash", "build: line kind"
    assert Head().findChild(Line).kind == "thin", "build: default line"
    with pytest.raises(ValueError):
        Head(line="dotted")
        pytest.fail("build: unknown line kind")

    # step : 오른쪽 자식 - 선 뒤에 차례로
    _a, _b = QPushButton("a"), QPushButton("b")
    _head.Add(_a)
    _head.Add(_b)
    _row = _head.layout()
    assert [_row.itemAt(_i).widget() for _i in range(_row.count())][-2:] == [_a, _b], "add: right end in order"

    # step : config - 자식은 adapter 로, 선 꾸밈은 QSS
    _space = Config_Space()
    _space.Load(_RESOURCE)
    _page = Popup()
    Fill(_page, Node.From_dict(_space.Get()))
    _page.show()
    _built = _page.items.Find("box.head")
    assert _built.items.run.text() == "Run", "config: child by adapter"
    assert _built.findChild(Line).line_width == 4, "config: line styled by QSS"
