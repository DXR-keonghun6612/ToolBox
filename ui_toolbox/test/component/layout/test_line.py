"""line - 종류마다 굵기와 크기, QSS 로 굵기와 색 덮기, 그리기, 인자 실패."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from ui_toolbox.component.layout._line import KINDS, WIDTHS, Line


def test_line_flow():
    # step : 종류 - 기본 굵기, 직각 방향 고정
    for _kind in KINDS:
        _line = Line(_kind)
        assert _line.kind == _kind and _line.line_width == WIDTHS[_kind], f"kind: {_kind} width"
        assert _line.maximumHeight() == WIDTHS[_kind], f"kind: {_kind} fixed height"
    with pytest.raises(ValueError):
        Line("dotted")
        pytest.fail("kind: unknown kind")

    # step : 세로 - 직각 방향 고정, 선 방향으로 늘어남
    _vertical = Line("thick", vertical=True)
    assert _vertical.maximumWidth() == WIDTHS["thick"], "vertical: fixed width"
    assert _vertical.sizePolicy().verticalPolicy() == QSizePolicy.Policy.Expanding, "vertical: grows along"
    with pytest.raises(TypeError):
        Line("thin", vertical="yes")
        pytest.fail("vertical: not a bool")

    # step : QSS - 종류로 골라 굵기를 덮음, 색
    _root = QWidget()
    _lay = QVBoxLayout(_root)
    _thin, _thick = Line("thin"), Line("thick")
    _lay.addWidget(_thin)
    _lay.addWidget(_thick)
    _root.setStyleSheet('Line { color: #ff0000; } Line[kind="thick"] { qproperty-line_width: 5; }')
    _root.show()
    assert _thick.line_width == 5 and _thick.maximumHeight() == 5, "qss: thick width overridden"
    assert _thin.line_width == WIDTHS["thin"], "qss: thin keeps default"
    assert _thin.palette().color(QPalette.ColorRole.WindowText).name() == "#ff0000", "qss: color"

    # step : 그리기 - 종류마다 오류 없이
    for _kind in KINDS:
        _w = Line(_kind)
        _w.resize(40, _w.line_width)
        assert not _w.grab().isNull(), f"paint: {_kind}"
