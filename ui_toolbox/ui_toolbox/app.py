"""앱 수명 - `QApplication` 을 세우고 page 를 띄우고 루프를 돎. 앱 설정 파일 읽기.

- 무엇을 띄우는지 모름 - page 를 짓는 콜러블을 받음
- palette 는 앱에 한 번, 같은 토큰을 콜러블에 넘김 - page(`Main`)의 공통 style 이 같은 토큰에서 나옴
- 앱 설정 파일이 없으면 설정 클래스의 기본값으로 짓고 그 경로에 씀 - 소비처의 앱 진입이 부름
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from PySide6.QtWidgets import QApplication, QWidget
from python_toolbox.config import Config, Config_Space
from python_toolbox.file import Write_to

from .style._style import Palette, Tokens

__all__ = ["Load_app_config", "Run"]

C_Type = TypeVar("C_Type", bound=Config)


def Load_app_config(config_class: type[C_Type], meta_path: str | Path) -> C_Type:
    """앱 설정 - 파일이 있으면 읽어 짓고, 없으면 설정 클래스의 기본값으로 짓고 그 경로에 씀.

    Args:
        config_class: 앱 설정 클래스 - 칸마다 기본값.
        meta_path: 앱 설정 파일의 경로. 없는 폴더는 만듦.

    Raises:
        FileNotFoundError, ValueError, KeyError: `Config_Space.Load` 그대로 - 못 읽음, 맵 아님, `file@` 오류.
        TypeError: 설정 짓기의 오류 그대로 - 모르는 칸, 칸 값 타입.
        OSError: 기본값 파일을 못 씀.
    """
    _path = Path(meta_path)
    if not _path.is_file():
        _config = config_class()
        _path.parent.mkdir(parents=True, exist_ok=True)
        _written = Write_to(_path, _config.Serialize())
        if _written.code:
            raise OSError(f"{_path}: {_written.reason}")
        return _config
    _meta_space = Config_Space()
    _meta_space.Load(_path)
    return config_class.From_dict(_meta_space.Get(raw=True))


def Run(build: Callable[[dict[str, Any]], QWidget], tokens: dict[str, Any] | None = None,
        size: tuple[int, int] = (1280, 860)) -> int:
    """앱을 세우고 page 를 띄운 뒤 루프를 돎.

    Args:
        build: 토큰 맵을 받아 page 를 짓는 콜러블 - `lambda t: My_page("page.yaml", tokens=t)`. palette 가 선 뒤에 불림.
        tokens: 덮을 토큰 - `Tokens` 의 이름.
        size: 창 크기 `(폭, 높이)`.

    Returns:
        프로세스 종료 코드.

    Raises:
        KeyError: 모르는 토큰 이름일 때.
    """
    _tokens = Tokens(**(tokens or {}))
    _app = QApplication.instance() or QApplication(sys.argv)
    _app.setStyle("Fusion")              # 플랫폼 테마가 palette 를 덮지 않게
    _app.setPalette(Palette(_tokens))
    _page = build(_tokens)
    _page.resize(*size)
    _page.show()
    return _app.exec()
