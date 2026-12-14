"""component 등록표 - 찾기, 소비처 등록, control 계약 이행 흐름.

ui_toolbox 의 것은 키가 클래스 이름. `Registry` 는 목록 · 지우기가 없어 기대한 이름이 다 있는지만 봄. 소비처 등록은 같은
세션 안에만 남음.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget

from ui_toolbox.component import COMPONENTS

#: 표에 있어야 할 것.
_CONTROLS = ["Bool_Check", "Bool_Toggle", "Int_Spin", "Float_Spin", "Int_Slider", "Float_Slider", "Str_Text",
             "List_Text", "Path_Text", "Paths_Text", "Choice_Combo", "Choice_Radio", "Choices_Check", "Readout"]
_OTHERS = ["Table_View", "Tree_View", "Progress_Bar", "Raster_Editor", "Line", "Head", "Section"]


def test_registry_flow():
    # 단계 : 찾기 - 키는 클래스 이름, 위젯
    for _name in _CONTROLS + _OTHERS:
        _cls = COMPONENTS.Get(_name)
        assert _cls.__name__ == _name, f"get: key {_name} vs class name {_cls.__name__}"
        assert issubclass(_cls, QWidget), f"get: {_name} is not a widget"

    # 단계 : control 계약 이행 - 이름 규약 셋
    for _name in _CONTROLS:
        for _attr in ("Value", "Set_value", "value_changed"):
            assert hasattr(COMPONENTS.Get(_name), _attr), f"contract: {_name} has no {_attr}"

    # 실패 갈래 : 없는 이름, 소문자 key 아님
    with pytest.raises(KeyError):
        COMPONENTS.Get("Nothing")
    with pytest.raises(KeyError):
        COMPONENTS.Get("table_view")

    # 단계 : 소비처 등록 - 이름을 직접 줌
    class Pose_Edit(QWidget):
        pass

    assert COMPONENTS.Register("Pose_Edit")(Pose_Edit) is Pose_Edit, "consumer: returns the class - a decorator"
    assert COMPONENTS.Get("Pose_Edit") is Pose_Edit, "consumer: found by the given name"

    # 실패 갈래 : 겹침, 위젯 아님, 클래스 아님
    with pytest.raises(KeyError):
        COMPONENTS.Register("Pose_Edit")(Pose_Edit)
    with pytest.raises(KeyError):
        COMPONENTS.Register("Table_View")(type("Table_View", (QWidget,), {}))
    with pytest.raises(TypeError):
        COMPONENTS.Register("Plain")(type("Plain", (), {}))
    with pytest.raises(TypeError):
        COMPONENTS.Register("Pose_instance")(Pose_Edit())
