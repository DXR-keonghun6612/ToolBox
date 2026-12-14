"""frame - page 틀(`Main`, `Popup`)과 popup page 등록표. config 를 모름."""

from __future__ import annotations

from python_toolbox.registry import Registry

from ._popup import Popup

__all__ = ["PAGES"]

#: 등록표 - 이름 -> link 로 쥘 popup page 클래스. 그 page 의 모듈이 import 때 올림.
PAGES: Registry[type[Popup]] = Registry("page", Popup)
