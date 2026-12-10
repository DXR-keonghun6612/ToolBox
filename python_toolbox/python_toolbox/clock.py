"""시각 값 - 지금 시각, 지난 시간, 글과 시각 사이 변환, 상대 기간. 다른 모듈을 모름."""

from __future__ import annotations

from dataclasses import dataclass

from datetime import datetime, date, time, timezone
from dateutil.relativedelta import relativedelta


class Time_Utils():
    """Date and time helpers."""
    @staticmethod
    def Stamp(set_timezone: timezone | None = None):
        """Returns the current time.

        Args:
            set_timezone: Optional timezone for ``datetime.now``.

        Returns:
            The current ``datetime``.
        """
        return datetime.now(set_timezone)

    @staticmethod
    def Get_term(
        standard_time: datetime, set_timezone: timezone | None = None
    ):
        """Returns elapsed time from a reference timestamp.

        Args:
            standard_time: Reference datetime.
            set_timezone: Optional timezone applied to the current timestamp.

        Returns:
            A ``timedelta`` between now and ``standard_time``.
        """
        return Time_Utils.Stamp(set_timezone) - standard_time

    @staticmethod
    def Make_text_from(
        src: datetime | date | time | None = None, d_fmt: str | None = None
    ):
        """Formats a date/time object as text.

        Args:
            src: Source object. If omitted, the current time is used.
            d_fmt: Optional ``strftime`` format. If omitted, ISO format is used.

        Returns:
            A formatted date/time string.
        """
        _time = Time_Utils.Stamp() if src is None else src
        if d_fmt is None:
            return _time.isoformat()
        return _time.strftime(d_fmt)

    @staticmethod
    def Make_time_from(
        src: str, d_fmt: str | None = None,
        use_microsec: bool = False,
        use_timezone: bool = False
    ):
        """Parses text into a ``datetime``.

        Args:
            src: Input string to parse.
            d_fmt: Optional explicit ``strptime`` format.
            use_microsec: Whether to expect microseconds in the default ISO
                format.
            use_timezone: Whether to expect timezone info in the default ISO
                format.

        Returns:
            A parsed ``datetime`` instance.

        Raises:
            ValueError: If parsing fails.
        """
        if d_fmt is not None:
            _date_format = d_fmt
        else:  # iso
            _date_format = "%Y-%m-%dT%H:%M:%S"
            _date_format += ".%f" if use_microsec else ""
            _date_format += "%z" if use_timezone else ""

        _datetime = datetime.strptime(src, _date_format)
        return _datetime

    @dataclass
    class Relative():
        """Serializable wrapper for ``dateutil.relativedelta``.

        Attributes:
            years: Relative year offset.
            months: Relative month offset.
            weeks: Relative week offset.
            days: Relative day offset.
            hours: Relative hour offset.
            minutes: Relative minute offset.
            seconds: Relative second offset.
            microseconds: Relative microsecond offset.
        """
        years: int = 0
        months: int = 0
        weeks: int = 0
        days: int = 0
        hours: int = 0
        minutes: int = 0
        seconds: int = 0
        microseconds: int = 0

        @classmethod
        def from_delta(cls, delta: relativedelta) -> Time_Utils.Relative:
            """Builds a ``Relative`` instance from a ``relativedelta``."""
            return cls(
                years=delta.years,
                months=delta.months,
                weeks=delta.weeks,
                days=delta.days,
                hours=delta.hours,
                minutes=delta.minutes,
                seconds=delta.seconds,
                microseconds=delta.microseconds
            )

        def to_delta(self) -> relativedelta:
            """Converts the wrapper back to a ``relativedelta``."""
            return relativedelta(
                years=self.years,
                months=self.months,
                weeks=self.weeks,
                days=self.days,
                hours=self.hours,
                minutes=self.minutes,
                seconds=self.seconds,
                microseconds=self.microseconds
            )
