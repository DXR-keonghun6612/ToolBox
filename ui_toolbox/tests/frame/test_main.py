"""main 틀 - config 없이 짓고, 처음 크기, 닫힐 때 멈출 것을 넣은 차례로 부름.

입력 파일 없음.
"""

from __future__ import annotations

import pytest

from ui_toolbox.frame._main import Main


def test_main_flow():
    # step : 짓기 - config 없이, 비어 있음
    _m = Main()
    assert _m.centralWidget() is None, "build: no config, empty"

    # step : 처음 크기 - (폭, 높이), 둘이 아니면 실패
    _sized = Main(size=[300, 200])
    assert (_sized.width(), _sized.height()) == (300, 200), "size: width, height"
    with pytest.raises(ValueError):
        Main(size=[300])
        pytest.fail("size: not two values")

    # step : 닫힐 때 - 넣은 차례로 부름
    _got: list = []
    _m.On_close(lambda: _got.append("a"))
    _m.On_close(lambda: _got.append("b"))
    _m.close()
    assert _got == ["a", "b"], "close: stops in order"
