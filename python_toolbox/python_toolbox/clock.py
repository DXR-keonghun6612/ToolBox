"""시각 값 - 지금 시각, 지난 시간, 글과 시각 사이 변환. 다른 모듈을 모름.

쓰는 쪽은 모듈로 - `clock.Now()`, `clock.To_text(...)`.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone


def Now(zone: timezone | None = None) -> datetime:
    """지금 시각.

    Args:
        zone: 시간대. 없으면 이 기계의 지역 시각, 시간대 정보 없음.
    """
    return datetime.now(zone)


def Since(start: datetime, zone: timezone | None = None) -> timedelta:
    """`start` 부터 지금까지 지난 시간.

    Args:
        start: 기준 시각.
        zone: 지금 시각의 시간대 - `start` 와 같은 꼴이어야 뺄 수 있음.
    """
    return Now(zone) - start


def To_text(
    when: datetime | date | time | None = None, fmt: str | None = None, timespec: str = "auto"
) -> str:
    """시각을 글로.

    Args:
        when: 시각. 없으면 지금.
        fmt: `strftime` 형식. 없으면 ISO.
        timespec: ISO 의 자리 - `isoformat` 의 그것(`"milliseconds"` 등). 날짜만 있는 값은 안 씀.
    """
    _when = Now() if when is None else when
    if fmt is not None:
        return _when.strftime(fmt)
    if isinstance(_when, (datetime, time)):
        return _when.isoformat(timespec=timespec)
    return _when.isoformat()


def From_text(text: str, fmt: str | None = None, microsec: bool = False, zoned: bool = False) -> datetime:
    """글을 시각으로.

    Args:
        text: 글.
        fmt: `strptime` 형식. 없으면 ISO(`%Y-%m-%dT%H:%M:%S`).
        microsec: ISO 형식에 마이크로초가 있음.
        zoned: ISO 형식에 시간대가 있음.

    Raises:
        ValueError: 형식과 맞지 않음.
    """
    if fmt is None:
        fmt = "%Y-%m-%dT%H:%M:%S" + (".%f" if microsec else "") + ("%z" if zoned else "")
    return datetime.strptime(text, fmt)
