"""section - 머리 줄과 아래 영역, 아래 영역 숨기기와 `folded`, config 의 `place.slot`.

접기 버튼, 크기 다시 나누기는 builder 의 일 - `test/page/test_place.py`.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QLabel, QPushButton, QWidget

from ui_toolbox.component.layout._section import Section
from ui_toolbox.builder import Fill


def test_section_flow():
    # step : 짓기 - 제목, 툴팁, 아래 영역 보임
    _s = Section("Tools", tooltip="tip")
    assert _s.title() == "Tools" and _s.toolTip() == "tip", "build: title, tooltip"
    assert not _s.is_folded() and _s.head_height() > 0, "build: open, head height"
    with pytest.raises(TypeError):
        Section(tooltip=1)
        pytest.fail("build: tooltip not text")

    # step : 붙이기 - 머리 줄 앞, 머리 줄 끝, 아래 영역
    _lead, _button, _body = QPushButton("<"), QPushButton("run"), QLabel("body")
    _s.lead(_lead)
    _s.add(_button)
    _s.add_body(_body)
    _row = _s.layout().itemAt(0).layout()
    assert _row.itemAt(0).widget() is _lead and _row.itemAt(_row.count() - 1).widget() is _button, "add: lead, tail"
    _s.show()
    assert _body.isVisible(), "add: body shown"

    # step : 숨기기 - 아래 영역만, 바뀔 때만 신호
    _got: list = []
    _s.folded.connect(_got.append)
    _s.set_folded(True)
    _s.set_folded(True)
    assert _got == [True] and _s.is_folded(), "fold: one signal"
    assert not _body.isVisible() and _button.isVisible(), "fold: body hidden, head shown"
    _s.set_folded(False)
    assert _got == [True, False] and _body.isVisible(), "unfold: shown again"

    # step : config - slot 이 head 면 머리 줄, 없으면 아래 영역
    _page = QWidget()
    Fill(_page, {
        "class": "qt_QVBoxLayout",
        "items": {
            "box": {
                "class": "qt_QVBoxLayout",
                "items": {
                    "sec": {
                        "class": "Section",
                        "args": {"title": "T"},
                        "items": {
                            "run": {"class": "qt_QPushButton", "place": {"slot": "head"}},
                            "text": {"class": "qt_QLabel"},
                        },
                    },
                },
            },
        },
    })
    _built = _page.items.find("box.sec")
    _built_row = _built.layout().itemAt(0).layout()
    assert _built_row.itemAt(_built_row.count() - 1).widget() is _built.items.run, "config: slot head"
    assert _built.items.text.parent() is not _built, "config: body child under the lower area"
    with pytest.raises(ValueError):
        Fill(QWidget(), {
            "class": "qt_QVBoxLayout",
            "items": {"box": {"class": "Section", "items": {"x": {"class": "qt_QLabel", "place": {"slot": "side"}}}}},
        })
        pytest.fail("config: unknown slot")
