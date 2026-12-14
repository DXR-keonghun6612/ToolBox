"""section - 머리 줄과 아래 영역, 아래 영역 숨기기와 `folded`, config 의 `place.slot`.

접기 버튼, 크기 다시 나누기는 builder 의 일 - `tests/builder/test_place.py`.
입력 `tests/resource/component/section.yaml` : 경우 - `slot`(머리 줄 `run`, 아래 영역 `text`), `unknown_slot`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from python_toolbox.config import Config_Space

from ui_toolbox.builder import Fill, Node
from ui_toolbox.component.layout._section import Section
from ui_toolbox.frame._popup import Popup

_RESOURCE = Path(__file__).parents[2] / "resource" / "component" / "section.yaml"


def _page(case: str) -> QWidget:
    """경우 하나를 읽어(소비처와 같은 길) 빈 Popup 에 채움."""
    _space = Config_Space()
    _space.Load(_RESOURCE)
    _w = Popup()
    Fill(_w, Node.From_dict(_space.Get(case)))
    return _w


def test_section_flow():
    # step : 짓기 - 제목, 툴팁, 아래 영역 보임
    _s = Section("Tools", tooltip="tip")
    assert _s.Title() == "Tools" and _s.toolTip() == "tip", "build: title, tooltip"
    assert not _s.Is_folded() and _s.Head_height() > 0, "build: open, head height"
    with pytest.raises(TypeError):
        Section(tooltip=1)
        pytest.fail("build: tooltip not text")

    # step : 붙이기 - 머리 줄 앞, 머리 줄 끝, 아래 영역
    _lead, _button, _body = QPushButton("<"), QPushButton("run"), QLabel("body")
    _s.Lead(_lead)
    _s.Add(_button)
    _s.Add_body(_body)
    _row = _s.layout().itemAt(0).layout()
    assert _row.itemAt(0).widget() is _lead and _row.itemAt(_row.count() - 1).widget() is _button, "add: lead, tail"
    _s.show()
    assert _body.isVisible(), "add: body shown"

    # step : 숨기기 - 아래 영역만, 바뀔 때만 신호
    _got: list = []
    _s.folded.connect(_got.append)
    _s.Set_folded(True)
    _s.Set_folded(True)
    assert _got == [True] and _s.Is_folded(), "fold: one signal"
    assert not _body.isVisible() and _button.isVisible(), "fold: body hidden, head shown"
    _s.Set_folded(False)
    assert _got == [True, False] and _body.isVisible(), "unfold: shown again"

    # step : config - slot 이 head 면 머리 줄, 없으면 아래 영역
    _root = _page("slot")                          # root 를 쥠 - 안 쥐면 Qt 객체가 지워짐
    _built = _root.items.Find("box.sec")
    _built_row = _built.layout().itemAt(0).layout()
    assert _built_row.itemAt(_built_row.count() - 1).widget() is _built.items.run, "config: slot head"
    assert _built.items.text.parent() is not _built, "config: body child under the lower area"
    with pytest.raises(ValueError):
        _page("unknown_slot")
        pytest.fail("config: unknown slot")
