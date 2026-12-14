"""앱 수명 - `app.Run` 이 같은 토큰을 page 를 짓는 콜러블에 넘기고, 루프가 끝나면 종료 코드.

입력 파일 없음. page 는 빈 `Main`.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from ui_toolbox.app import Run
from ui_toolbox.frame._main import Main


def test_app_run_flow():
    # step : 같은 토큰이 콜러블로, 루프가 끝나면 종료 코드
    _seen: list = []

    def _build(tokens):
        _seen.append(tokens["accent"])
        QTimer.singleShot(0, QApplication.quit)          # 루프가 서면 바로 끝냄
        return Main()

    assert Run(_build, tokens={"accent": "#123456"}) == 0, "run: exit code"
    assert _seen == ["#123456"], "run: tokens passed to build"
