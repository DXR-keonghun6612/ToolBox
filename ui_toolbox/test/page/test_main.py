"""main 틀 - config 없이 짓고, 닫힐 때 멈출 것을 넣은 차례로 부름.

입력 파일 없음.
"""

from __future__ import annotations

from ui_toolbox.page._main import Main


def test_main_flow():
    # step : 짓기 - config 없이, 비어 있음
    _m = Main()
    assert _m.centralWidget() is None, "build: no config, empty"

    # step : 닫힐 때 - 넣은 차례로 부름
    _got: list = []
    _m.on_close(lambda: _got.append("a"))
    _m.on_close(lambda: _got.append("b"))
    _m.close()
    assert _got == ["a", "b"], "close: stops in order"
