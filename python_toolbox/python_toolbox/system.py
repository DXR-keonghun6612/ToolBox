"""실행 환경 차이 - Python 버전, OS. 다른 모듈을 모름."""

from __future__ import annotations
from enum import auto
from typing import (TypeVar, Union)


import sys
import platform

if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    from enum import Enum

    class StrEnum(str, Enum):
        @staticmethod
        def _generate_next_value_(name, start, count, last_values):
            return name.lower()


NUMBER = TypeVar("NUMBER", bound=Union[int, float])
PYTHON_VERSION = sys.version_info


class Operating_System():
    """Operating system helpers."""

    THIS_STYLE = platform.system().lower()

    class Name(StrEnum):
        """Normalized OS names used by :class:`Operating_System`."""
        WINDOW = auto()
        LINUX = auto()

    @staticmethod
    def Matches_os(name: Operating_System.Name | str = "window"):
        """Checks whether the current OS matches a target name.

        Args:
            name: OS name or enum value to compare against.

        Returns:
            ``True`` if the current OS matches ``name``.
        """
        return Operating_System.THIS_STYLE == name


class Server():
    """Placeholder server interface with OS-aware branching hooks."""
    is_window: bool = Operating_System.Matches_os()

    @classmethod
    def Connect_to(cls):
        """Initializes a server connection.

        Raises:
            NotImplementedError: Always raised until a backend is implemented.
        """
        raise NotImplementedError

    @classmethod
    def Disconnect_to(cls):
        """Terminates a server connection.

        Raises:
            NotImplementedError: Always raised until a backend is implemented.
        """
        raise NotImplementedError
