"""실행 환경 차이 - Python 버전, OS. 다른 모듈을 모름.

OS 마다 다른 동작(파일 잠금)은 여기서 갈라 같은 꼴로 내놓음.
"""
from __future__ import annotations

import os
import platform
import sys
import time
from enum import auto
from pathlib import Path
from types import TracebackType

if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    from enum import Enum

    class StrEnum(str, Enum):
        @staticmethod
        def _generate_next_value_(name, start, count, last_values):
            return name.lower()

if platform.system() == "Windows":
    import msvcrt
else:
    import fcntl

#: 이 프로세스의 Python 버전.
PYTHON_VERSION = sys.version_info


class Operating_System:
    """OS 판별."""

    class Name(StrEnum):
        """`platform.system()` 의 소문자 이름."""

        WINDOWS = auto()
        LINUX = auto()
        DARWIN = auto()

    #: 이 프로세스의 OS - `platform.system()` 의 소문자.
    THIS_STYLE = platform.system().lower()

    @classmethod
    def Matches_os(cls, name: Operating_System.Name | str = Name.WINDOWS) -> bool:
        """이 OS 가 `name` 인지."""
        return cls.THIS_STYLE == name


class File_Lock:
    """파일 하나로 거는 프로세스 사이 배타 잠금 - `with` 로 씀.

    POSIX 는 `fcntl.flock`, Windows 는 `msvcrt.locking`.
    잠금 파일은 지우지 않음 - 지우면 다른 프로세스가 새 파일에 따로 잠금을 걸 수 있음.

    Attributes:
        path: 잠금 파일. 없으면 만듦.
        wait: 다른 쪽이 쥐고 있으면 풀릴 때까지 기다림. 아니면 바로 `BlockingIOError`.
    """

    #: Windows 에서 다시 시도하는 간격(초) - `msvcrt` 는 기다리는 잠금이 없음.
    RETRY_SEC = 0.05

    def __init__(self, path: str | Path, wait: bool = True) -> None:
        self.path = Path(path)
        self.wait = wait
        self._fd: int | None = None

    def __enter__(self) -> File_Lock:
        """잠금을 걺.

        Raises:
            BlockingIOError: `wait` 가 아닌데 다른 쪽이 쥐고 있음.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        _fd = os.open(self.path, os.O_RDWR | os.O_CREAT)
        try:
            self._Lock(_fd)
        except BaseException:
            os.close(_fd)
            raise
        self._fd = _fd
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, trace: TracebackType | None
    ) -> None:
        if self._fd is None:
            return
        try:
            if Operating_System.Matches_os(Operating_System.Name.WINDOWS):
                os.lseek(self._fd, 0, os.SEEK_SET)
                msvcrt.locking(self._fd, msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(self._fd, fcntl.LOCK_UN)
        finally:
            os.close(self._fd)
            self._fd = None

    def _Lock(self, fd: int) -> None:
        if not Operating_System.Matches_os(Operating_System.Name.WINDOWS):
            fcntl.flock(fd, fcntl.LOCK_EX | (0 if self.wait else fcntl.LOCK_NB))
            return
        while True:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                return
            except OSError as _e:
                if not self.wait:
                    raise BlockingIOError(f"{self.path}: locked by another process") from _e
                time.sleep(self.RETRY_SEC)


class Server:
    """서버 연결 자리 - 아직 구현 없음."""

    is_window: bool = Operating_System.Matches_os()

    @classmethod
    def Connect_to(cls) -> None:
        """서버에 연결.

        Raises:
            NotImplementedError: 구현 전.
        """
        raise NotImplementedError

    @classmethod
    def Disconnect_to(cls) -> None:
        """서버 연결을 끊음.

        Raises:
            NotImplementedError: 구현 전.
        """
        raise NotImplementedError
