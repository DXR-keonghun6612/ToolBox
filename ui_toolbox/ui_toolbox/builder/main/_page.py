"""yaml 로 채운 main page - 소비처 root page 의 바탕."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QWidget
from python_toolbox.file import Make_dict_from

from ...page._main import Main
from ...style._style import Base, Tokens
from .. import Fill

__all__ = ["Main_page"]


class Main_page(Main):
    """root node 를 central widget 에 채운 main. 공통 style(`Base`)이 root 의 `style` 아래에 깔림.

    Attributes:
        items: root 의 배치에 드는 node
        link: root 의 popup
        action: root 의 `QAction`
    """

    def __init__(self, config: dict | str | Path, base: str | Path = ".", tokens: dict[str, Any] | None = None,
                 parent: QWidget | None = None) -> None:
        """Args:
        config: root node, 또는 그것을 담은 yaml 경로 - 경로면 `base` 는 그 폴더.
        base: `items` 파일 경로의 기준 폴더.
        tokens: 덮을 토큰 - `Tokens` 의 이름.
        parent: 부모 위젯.

        Raises:
            ValueError: config 파일을 맵으로 못 읽을 때. 나머지는 `Fill`, `Tokens` 와 같음.
        """
        super().__init__(parent)
        if not isinstance(config, dict):
            _path = Path(config)
            _read = Make_dict_from(_path)
            if _read.code or not isinstance(_read.data, dict):
                raise ValueError(f"cannot read a map from {_path} {_read.reason}")
            config, base = _read.data, _path.parent
        _body = QWidget()                                   # QMainWindow 는 제 layout 이 있음 - central widget 에 채움
        Fill(_body, config, base, Base(Tokens(**(tokens or {}))))
        self.setCentralWidget(_body)
        self.setWindowTitle(config.get("title", ""))
        self.items = _body.items
        self.link = _body.link
        self.action = _body.action

    def find(self, path: str) -> Any:
        """`items.find` - `.` 으로 이은 key 경로의 객체. `QWidget.find`(정적, WId)를 여기서 가림.

        Raises:
            KeyError: 없는 key 일 때, 중간 segment 가 container 가 아닐 때.
        """
        return self.items.find(path)
