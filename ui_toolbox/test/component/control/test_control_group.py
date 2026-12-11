"""묶음 - config 가 선언한 control 값을 `{key: 값}` 으로 읽고 씀, 바뀌면 전체 값, 계약 없는 자식은 값에 안 듦.

입력 파일 없음. config 는 test 안의 dict - key 는 설정의 field 이름 꼴.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget

from ui_toolbox.component.control._group import Control_group
from ui_toolbox.builder import Fill

_CONFIG = {"class": "qt_QVBoxLayout", "items": {"form": {"class": "Control_group", "items": {
    "max_deg": {"class": "Float_spin", "title": "UV 각도(deg)", "args": {"min": 0.0, "max": 90.0, "default": 30.0}},
    "overwrite": {"class": "Bool_check", "title": "덮어씀"},
    "note": {"class": "qt_QLabel", "args": {"text": "설명"}},
}}}}


def test_control_group_flow():
    # step : config 로 짓기 - 줄마다 title, 값은 control 만 key 로
    _root = QWidget()
    Fill(_root, _CONFIG)
    _group = _root.items.find("form")
    assert isinstance(_group, Control_group), "build: group from config"
    assert _group.layout().itemAt(0).widget().text() == "UV 각도(deg)", "build: row label is the title"
    assert _group.value() == {"max_deg": 30.0, "overwrite": False}, f"build: control values only {_group.value()}"

    # step : 쓰기 - 준 key 만, 신호 없음
    _seen: list = []
    _group.value_changed.connect(_seen.append)
    _group.set_value({"overwrite": True})
    assert _group.value() == {"max_deg": 30.0, "overwrite": True} and _seen == [], "set: given keys, no signal"

    # step : 바뀜 - control 하나가 바뀌면 전체 값
    _root.items.find("form.max_deg").setValue(45.0)
    assert _seen == [{"max_deg": 45.0, "overwrite": True}], f"change: whole value {_seen}"

    # step : 실패 - 없는 key, dict 아님, 겹치는 key
    with pytest.raises(KeyError):
        _group.set_value({"ghost": 1})
    with pytest.raises(TypeError):
        _group.set_value([1])
    with pytest.raises(KeyError):
        _group.add("max_deg", QWidget())
