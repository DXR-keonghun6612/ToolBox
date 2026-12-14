"""control 계약 - 열두 control 모두 같은 흐름.

계약 : `Value()`, `set_Value()` 는 신호 없음, 사람이 고치면 `value_changed(값)` 한 번. 공통 base 없음 - 이름 규약.
readout 은 사람이 못 고치므로 `value_changed` 가 안 남.
"""

from __future__ import annotations

from unittest import mock

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog
from PySide6.QtTest import QTest

from ui_toolbox.component.control._bool import Bool_Check, Bool_Toggle
from ui_toolbox.component.control._choice import Choice_Combo, Choice_Radio, Choices_Check
from ui_toolbox.component.control._number import Float_Slider, Float_Spin, Int_Slider, Int_Spin
from ui_toolbox.component.control._readout import Readout
from ui_toolbox.component.control._text import List_Text, Path_Text, Paths_Text, Str_Text


def _human(control, act, want, name: str) -> None:
    """사람의 조작 `act` 뒤 `value_changed` 한 번, 값 `want`. 이어서 `Set_value` 는 신호 없이 값만."""
    _got: list = []
    control.value_changed.connect(_got.append)
    act(control)
    assert _got == [want], f"{name}: human edit -> value_changed {_got}"
    assert control.Value() == want, f"{name} : Value() {control.Value()!r}"
    _got.clear()
    control.Set_value(want)
    assert _got == [], f"{name}: Set_value is silent"
    assert control.Value() == want, f"{name}: Value() after Set_value"


def test_contract_flow():
    # 단계 : 계약 이름 - 열두 control 모두 가짐
    _all = [Bool_Check(), Bool_Toggle("t"), Int_Spin(0, 10, 3), Float_Spin(0, 1, 0.5), Int_Slider(0, 100, 10),
            Float_Slider(0, 1, 0.5), Str_Text("a"), List_Text(["a"]), Path_Text(), Paths_Text(),
            Choice_Combo([1, 2], default=1), Choice_Radio(["x", "y"], default="x"), Choices_Check(["x", "y"])]
    for _c in _all:
        for _name in ("Value", "Set_value", "value_changed"):
            assert hasattr(_c, _name), f"contract: {type(_c).__name__} has no {_name}"

    # 단계 : bool
    _human(Bool_Check(), lambda c: c.click(), True, "Bool_Check")
    _human(Bool_Toggle("t"), lambda c: c.click(), True, "Bool_Toggle")

    # 단계 : 수
    _human(Int_Spin(0, 10, 3), lambda c: c.stepBy(1), 4, "Int_Spin")
    _human(Float_Spin(0, 1, 0.5, step=0.1), lambda c: c.stepBy(1), 0.6, "Float_Spin")
    _human(Int_Slider(0, 100, 10, step=5), lambda c: c._slider.setValue(4), 20, "Int_Slider")
    _human(Float_Slider(0, 1, 0.5, step=0.1), lambda c: c._spin.stepBy(1), 0.6, "Float_Slider")

    # 단계 : 글자
    _human(Str_Text("a"), lambda c: (QTest.keyClicks(c, "b"), QTest.keyClick(c, Qt.Key.Key_Return)), "ab", "Str_Text")
    _human(List_Text(None), lambda c: (QTest.keyClicks(c, "a, b"), QTest.keyClick(c, Qt.Key.Key_Return)),
           ["a", "b"], "List_Text")
    with mock.patch.object(QFileDialog, "getExistingDirectory", return_value="/etc"):
        _human(Path_Text(), lambda c: c._browse(), "/etc", "Path_Text")
    with mock.patch.object(QFileDialog, "getOpenFileNames", return_value=(["/a/1.png", "/a/2.png"], "")):
        _human(Paths_Text(), lambda c: c._browse(), ["/a/1.png", "/a/2.png"], "Paths_Text")

    # 단계 : 고르기
    _human(Choice_Combo([1, 2, 3], default=1), lambda c: c.setCurrentIndex(2), 3, "Choice_Combo")
    _human(Choice_Radio(["x", "y"], default="x"), lambda c: c._group.button(1).click(), "y", "Choice_Radio")
    _human(Choices_Check(["x", "y", "z"]), lambda c: c._group.button(2).click(), ["z"], "Choices_Check")

    # 단계 : readout - 신호 없음, 값은 그대로 오감
    _r = Readout([1, 2])
    _got: list = []
    _r.value_changed.connect(_got.append)
    _r.Set_value({"k": 1})
    assert _got == [] and _r.Value() == {"k": 1}, "Readout: value kept, silent"
    assert Readout([1, 2]).text() == "1, 2" and Readout(None).text() == "", "Readout: list joined by comma, None empty"
    assert Readout(3, display=lambda v: f"<{v}>").text() == "<3>", "Readout : display"
