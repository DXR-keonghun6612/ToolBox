"""head - 제목, 구분선, 오른쪽 자식. config 로 짓기, QSS 로 선 꾸미기."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QPushButton, QWidget

from ui_toolbox.component.layout._line import Line
from ui_toolbox.component.layout._head import Head
from ui_toolbox.builder import Fill


def test_head_flow():
    # step : 짓기 - 제목, 선 종류, 차례
    _head = Head("Tools", line="dash")
    assert _head.title() == "Tools", "build: title"
    _line = _head.findChild(Line)
    assert _line.kind == "dash", "build: line kind"
    assert Head().findChild(Line).kind == "thin", "build: default line"
    with pytest.raises(ValueError):
        Head(line="dotted")
        pytest.fail("build: unknown line kind")

    # step : 오른쪽 자식 - 선 뒤에 차례로
    _a, _b = QPushButton("a"), QPushButton("b")
    _head.add(_a)
    _head.add(_b)
    _row = _head.layout()
    assert [_row.itemAt(_i).widget() for _i in range(_row.count())][-2:] == [_a, _b], "add: right end in order"

    # step : config - 자식은 adapter 로, 선 꾸밈은 QSS
    _page = QWidget()
    Fill(
        _page,
        {
            "class": "qt_QVBoxLayout",
            "items": {
                "box": {
                    "class": "qt_QVBoxLayout",
                    "items": {
                        "head": {
                            "class": "Head",
                            "args": {"title": "T", "line": "thick"},
                            "items": {"run": {"class": "qt_QPushButton", "args": {"text": "Run"}}},
                        },
                    },
                },
            },
            "style": {"Head Line": {"qproperty-line_width": 4}},
        },
    )
    _page.show()
    _built = _page.items.find("box.head")
    assert _built.items.run.text() == "Run", "config: child by adapter"
    assert _built.findChild(Line).line_width == 4, "config: line styled by QSS"
