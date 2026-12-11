"""logging 기록을 받는 쪽에 넘기는 handler."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

from python_toolbox.output.log import Json_formatter

__all__ = ["Record_Handler"]


class Record_Handler(logging.Handler):
    """logging 기록 하나를 `Json_formatter` 의 dict 로 받는 쪽에 - 보통 `Progress_popup.record`.

    잇는 쪽이 logger 에 걸고 떼어 냄 - 작업 logger(`job`) 에 걸면 그 아래 job 의 기록이 다 옴.
    """

    def __init__(self, sink: Callable[[dict[str, Any]], Any]) -> None:
        """Args:
        sink: 기록 dict 를 받는 것.
        """
        super().__init__()
        self.setFormatter(Json_formatter())
        self._sink = sink

    def emit(self, record: logging.LogRecord) -> None:
        self._sink(json.loads(self.format(record)))
