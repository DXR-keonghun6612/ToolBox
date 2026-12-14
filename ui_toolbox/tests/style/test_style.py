"""공통 style - 토큰 덮기, palette, style 객체의 토큰 채움, 배치 간격."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QColor, QPalette

from ui_toolbox.style._style import TOKENS, Base, Palette, Space, Tokens


def test_style_flow():
    # 단계 : 토큰 - 기본 위에 덮음
    _t = Tokens(accent="#ff0000")
    assert _t["accent"] == "#ff0000" and _t["bg"] == TOKENS["bg"], "tokens: override on defaults"

    # 단계 : palette - 역할마다 토큰
    _p = Palette(_t)
    assert _p.color(QPalette.ColorRole.Highlight) == QColor("#ff0000"), "palette: Highlight from accent"
    assert _p.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText) == QColor(_t["disabled"]), "palette: disabled text"
    assert _p.color(QPalette.ColorGroup.Active, QPalette.ColorRole.ButtonText) == QColor(_t["fg"]), "palette: active text kept"

    # 단계 : style 객체 - 값의 토큰을 채움
    _b = Base(_t)
    assert _b["Readout"] == {"color": TOKENS["muted"]}, "base: token filled"
    assert all("{" not in _v for _props in _b.values() for _v in _props.values()), "base: no unfilled token"

    # 단계 : 배치 간격 - 토큰에서 셋
    assert Space(Tokens(gap=9)) == {"page_padding": 6, "box_padding": 0, "gap": 9}, "space: from tokens"

    # 실패 갈래 : 모르는 토큰
    with pytest.raises(KeyError):
        Tokens(nope="#000")
