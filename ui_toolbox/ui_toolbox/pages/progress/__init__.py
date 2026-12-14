"""진행 popup - 막대, 상태 줄, 로그 칸, 멈춤 · 닫기. 배치는 같은 폴더의 `progress.yaml`."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QWidget
from python_toolbox.config import Config_Space

from ...builder import Fill, Node
from ...frame import PAGES
from ...frame._popup import Popup
from ...task._progress import Progress
from ...task._run import Runner

__all__ = ["Progress_Popup"]

#: 배치 파일.
LAYOUT = Path(__file__).with_name("progress.yaml")


@PAGES.Register("Progress_Popup")
class Progress_Popup(Popup):
    """일 하나의 진행을 보이는 popup. 일을 모름 - 잇는 쪽이 `runner.Start` 를 부름.

    시작하면 띄움, 멈춤 버튼은 `runner.Request_stop`. 잠금은 잇는 쪽이 `runner.busy` 에 잇고,
    logger 기록은 `Record_Handler(popup.runner.progress.Record)`.

    Attributes:
        runner: 일을 돌리는 기능 - 진행 받기는 `runner.progress`
    """

    def __init__(self, progress: Progress | None = None, modal: bool = False, size: list[int] | None = None,
                 parent: QWidget | None = None) -> None:
        """Args:
        progress: 진행 받기 - 기록으로 진행을 세는 하위 클래스를 넣는 자리. 비면 `Progress`.
        modal: 부모를 막나.
        size: 처음 크기 `(폭, 높이)`. 비면 Qt 기본.
        parent: 부모 위젯.
        """
        super().__init__(modal=modal, result=False, size=size, parent=parent)
        _space = Config_Space()
        _space.Load(LAYOUT)
        Fill(self, Node.From_dict(_space.Get()))
        self.runner = Runner(progress, self)
        _view, _row = self.items.view.items, self.items.buttons.items
        _progress = self.runner.progress
        _progress.begun.connect(self._on_begun)
        _progress.counted.connect(_view.bar.Report)
        _progress.stated.connect(_view.state.setText)
        _progress.lined.connect(_view.log.appendPlainText)
        _progress.ended.connect(self._on_ended)
        _row.stop.clicked.connect(self._on_stop)
        _row.close.clicked.connect(self.close)

    def _on_begun(self, total: int) -> None:
        self.items.view.items.log.clear()
        self.items.buttons.items.stop.setEnabled(True)
        self.items.buttons.items.close.setEnabled(False)
        self.show()

    def _on_ended(self, code: int, message: str) -> None:
        self.items.buttons.items.stop.setEnabled(False)
        self.items.buttons.items.close.setEnabled(True)

    def _on_stop(self) -> None:
        self.items.buttons.items.stop.setEnabled(False)
        self.runner.Request_stop()
