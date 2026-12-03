"""adapter - config 의 자식(`items`)을 받는 클래스가 자식을 놓는 법. 상태 없음 - classmethod 만.

- adapter 가 있는 클래스만 자식을 받음 - 잎은 adapter 가 없음
- `ARGS` - 자식을 놓는 데 쓰는 단순 인자 -> 기본값(`vertical` 등). config `args` 에서 빼서 adapter 가 Qt 값으로 바꿈, 나머지는 생성자로
- `PLACE` - 자식 node 의 `place` 에서 받는 키. 밖의 키는 builder 가 실패로
- 직접 만든 component 는 제 adapter 를 클래스 속성 `ADAPTER` 로 듦 - builder 가 읽음. Qt 클래스의 것은 builder 안
"""

from __future__ import annotations

from typing import Any, ClassVar

from PySide6.QtWidgets import QMenuBar, QWidget

__all__ = ["Adapter"]


class Adapter:
    """자식을 받는 클래스 하나의 짓기, 놓기. 파생이 `Add` 를 둠."""

    #: adapter 가 처리하는 단순 인자 -> 기본값.
    ARGS: ClassVar[dict[str, Any]] = {}
    #: 자식의 `place` 에서 받는 키.
    PLACE: ClassVar[frozenset[str]] = frozenset()

    @classmethod
    def Make(cls, widget_cls: type, args: dict, own: dict, parent: QWidget | None) -> QWidget:
        """`widget_cls(**args, parent=parent)` 뒤 단순 인자를 걺. `parent` 가 None 이면 안 넘김.

        Args:
            widget_cls: 지을 클래스.
            args: 생성자 인자 - 단순 인자는 빠진 것.
            own: 단순 인자 - `ARGS` 의 기본값 위에 config 의 것.
            parent: Qt 부모.
        """
        _w = widget_cls(**args) if parent is None else widget_cls(**args, parent=parent)
        cls.Apply(_w, own)
        return _w

    @classmethod
    def Apply(cls, widget: QWidget, own: dict) -> None:
        """단순 인자를 위젯에 걺. 단순 인자가 없으면 할 것 없음.

        Raises:
            TypeError, ValueError: 단순 인자의 값이 어긋날 때 - 파생이 냄.
        """

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        """자식 하나를 끝에 놓음. `place` 는 `PLACE` 안의 키만 - builder 가 검사함.

        Raises:
            ValueError: `place` 의 값이 어긋날 때 - 파생이 냄.
        """
        raise NotImplementedError(f"{cls.__name__}.Add")

    @classmethod
    def Menu_bar(cls, holder: QWidget) -> QMenuBar:
        """메뉴 막대 - 처음 부를 때 지음.

        Raises:
            TypeError: 메뉴 막대를 걸 자리가 없는 클래스.
        """
        raise TypeError(f"{type(holder).__name__} has no place for a menu bar - needs a QLayout node")
