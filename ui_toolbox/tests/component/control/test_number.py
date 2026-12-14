"""수 control - 빈 값, 슬라이더 따라감, 스냅 흐름.

빈 값 : `empty` 글자를 줄 때만 켜짐. 하한 한 칸 아래가 빈 값 자리, 스핀은 그 글자를 보임. 글자를 다 지워도 빈 값.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from ui_toolbox.component.control._number import Float_Slider, Float_Spin, Int_Slider, Int_Spin


def test_number_flow():
    # 단계 : 빈 값 꺼짐 - None 은 실패
    _plain = Int_Spin(0, 10, 3)
    assert _plain.minimum() == 0, "empty off: minimum unchanged"
    with pytest.raises(ValueError):
        _plain.Set_value(None)
    with pytest.raises(ValueError):
        Int_Spin(0, 10, None)

    # 실패 갈래 : 빈 글자 empty - Qt 가 끔으로 읽음
    with pytest.raises(ValueError):
        Int_Spin(0, 10, 3, empty="")

    # 단계 : 빈 값 켜짐 - 하한 한 칸 아래, 그 글자를 보임
    _f = Float_Spin(0.0, 1.0, None, step=0.1, empty="auto")
    assert _f.Value() is None and _f.text() == "auto", "empty: starts None, text shown"
    assert _f.minimum() == pytest.approx(-0.1), "empty: sentinel one step below minimum"
    _f.Set_value(0.4)
    assert _f.Value() == pytest.approx(0.4), "empty: set value"
    _f.Set_value(None)
    assert _f.Value() is None, "empty: set None"

    # 단계 : 글자를 다 지우면 빈 값
    _i = Int_Spin(0, 10, 5, empty="auto")
    _i.show()
    _got: list = []
    _i.value_changed.connect(_got.append)
    _le = _i.lineEdit()
    _le.selectAll()
    QTest.keyClick(_le, Qt.Key.Key_Delete)
    QTest.keyClick(_le, Qt.Key.Key_Return)
    assert _i.Value() is None and _got and _got[-1] is None, "clear: empty, value_changed(None)"

    # 단계 : 슬라이더 - 스핀을 따라감, 빈 값이면 하한에서 empty 속성
    _s = Float_Slider(0.0, 1.0, 0.5, step=0.1, empty="auto")
    assert _s._slider.value() == 5, "slider: initial position"
    _s.Set_value(None)
    assert _s.Value() is None and _s._slider.value() == 0, "slider: empty at minimum"
    assert _s._slider.property("empty") is True, "slider: empty property"
    _s.Set_value(0.8)
    assert _s._slider.value() == 8 and _s._slider.property("empty") is False, "slider: follows a value"

    # 단계 : 빈 슬라이더를 누르면 그 자리 값이 생김
    _s.Set_value(None)
    _got = []
    _s.value_changed.connect(_got.append)
    _s._slider.sliderPressed.emit()
    assert _s.Value() == pytest.approx(0.0) and _got, "slider: press on empty gives minimum"

    # 단계 : 스냅 - 한 번만 내고 스냅한 값
    _n = Int_Slider(0, 100, 10, step=5, snaps=[50])
    _got = []
    _n.value_changed.connect(_got.append)
    _n._slider.setValue(9)
    assert _got == [50] and _n.Value() == 50, f"snap: {_got}"
