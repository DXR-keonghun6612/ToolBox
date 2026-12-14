"""묶음 - config 가 선언한 control 값을 `{key: 값}` 으로 읽고 씀, 바뀌면 전체 값, 계약 없는 자식은 값에 안 듦.

입력 `tests/resource/component/control_group.yaml` : `form`(Control_Group) - `max_deg`(Float_Spin), `overwrite`(Bool_Check),
`note`(qt_QLabel). key 는 설정의 field 이름 꼴.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QWidget
from python_toolbox.config import Config_Space

from ui_toolbox.builder import Fill, Node
from ui_toolbox.component.control._group import Control_Group
from ui_toolbox.frame._popup import Popup

_RESOURCE = Path(__file__).parents[2] / "resource" / "component" / "control_group.yaml"


def test_control_group_flow():
    # step : config 로 짓기 - 줄마다 title, 값은 control 만 key 로
    _space = Config_Space()
    _space.Load(_RESOURCE)
    _root = Popup()
    Fill(_root, Node.From_dict(_space.Get()))
    _group = _root.items.Find("form")
    assert isinstance(_group, Control_Group), "build: group from config"
    assert _group.layout().itemAt(0).widget().text() == "UV 각도(deg)", "build: row label is the title"
    assert _group.Value() == {"max_deg": 30.0, "overwrite": False}, f"build: control values only {_group.Value()}"

    # step : 쓰기 - 준 key 만, 신호 없음
    _seen: list = []
    _group.value_changed.connect(_seen.append)
    _group.Set_value({"overwrite": True})
    assert _group.Value() == {"max_deg": 30.0, "overwrite": True} and _seen == [], "set: given keys, no signal"

    # step : 바뀜 - control 하나가 바뀌면 전체 값
    _root.items.Find("form.max_deg").setValue(45.0)
    assert _seen == [{"max_deg": 45.0, "overwrite": True}], f"change: whole value {_seen}"

    # step : 실패 - 없는 key, dict 아님, 겹치는 key
    with pytest.raises(KeyError):
        _group.Set_value({"ghost": 1})
    with pytest.raises(TypeError):
        _group.Set_value([1])
    with pytest.raises(KeyError):
        _group.Add("max_deg", QWidget())
