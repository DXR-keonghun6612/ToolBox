"""시각 값 - 지금 시각, 지난 시간, 글과 시각 사이 변환. 다른 모듈을 모름."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone


class Time_Utils:
    """시각 도우미."""

    @classmethod
    def Stamp(cls, set_timezone: timezone | None = None) -> datetime:
        """지금 시각.

        Args:
            set_timezone: 시간대. 없으면 이 기계의 지역 시각, 시간대 정보 없음.
        """
        return datetime.now(set_timezone)

    @classmethod
    def Get_term(cls, standard_time: datetime, set_timezone: timezone | None = None) -> timedelta:
        """`standard_time` 부터 지금까지 지난 시간.

        Args:
            standard_time: 기준 시각.
            set_timezone: 지금 시각의 시간대 - `standard_time` 과 같은 꼴이어야 뺄 수 있음.
        """
        return cls.Stamp(set_timezone) - standard_time

    @classmethod
    def Make_text_from(cls, src: datetime | date | time | None = None, d_fmt: str | None = None) -> str:
        """시각을 글로.

        Args:
            src: 시각. 없으면 지금.
            d_fmt: `strftime` 형식. 없으면 ISO.
        """
        _time = cls.Stamp() if src is None else src
        return _time.isoformat() if d_fmt is None else _time.strftime(d_fmt)

    @classmethod
    def Make_time_from(
        cls, src: str, d_fmt: str | None = None, use_microsec: bool = False, use_timezone: bool = False
    ) -> datetime:
        """글을 시각으로.

        Args:
            src: 글.
            d_fmt: `strptime` 형식. 없으면 ISO(`%Y-%m-%dT%H:%M:%S`).
            use_microsec: ISO 형식에 마이크로초가 있음.
            use_timezone: ISO 형식에 시간대가 있음.

        Raises:
            ValueError: 형식과 맞지 않음.
        """
        if d_fmt is None:
            d_fmt = "%Y-%m-%dT%H:%M:%S" + (".%f" if use_microsec else "") + ("%z" if use_timezone else "")
        return datetime.strptime(src, d_fmt)
