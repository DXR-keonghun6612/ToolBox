"""table 머리글 - 칸 폭. `view` 는 `Table_view` 안의 `QTreeView`.

- 비율 칸은 칸 선언의 `width` 비율로 잡고, 표 폭이 바뀌면 지금 비율대로 다시 나눔 - 사람이 끈 폭도 비율로 남음
- `width: content` 칸은 Qt 내용 맞춤 - 비율 칸은 표 폭에서 보이는 내용 맞춤 칸을 뺀 나머지를 나눔. 자투리는 마지막 보이는 비율 칸
- 폭을 정하는 것만 - 칸 숨기기, 언제 다시 맞출지는 `Table_view`
"""

from __future__ import annotations

from PySide6.QtWidgets import QHeaderView, QTreeView

from ._column import CONTENT

__all__ = ["Fit_columns", "Is_content", "Shown_columns", "Size_columns"]

#: 칸 하나의 가장 작은 폭(px) - 맞출 때 칸이 사라지지 않게.
_MIN_WIDTH = 20

#: 처음 폭(px) - 선언 비율의 평균인 칸의 폭. 표 폭에 맞출 때 비율만 남음.
_UNIT = 100


def Shown_columns(view: QTreeView) -> list[int]:
    """보이는 칸 자리, 표 차례."""
    return [_c for _c in range(view.model().columnCount()) if not view.isColumnHidden(_c)]


def Is_content(view: QTreeView, column: int) -> bool:
    """내용 맞춤 칸인가."""
    return view.header().sectionResizeMode(column) == QHeaderView.ResizeMode.ResizeToContents


def Size_columns(view: QTreeView, columns: list[dict]) -> None:
    """내용 맞춤 칸은 Qt 내용 맞춤으로, 나머지는 칸 선언의 `width` 를 비율로 한 번 넣음 - 숨긴 칸도 다시 보일 때 그 비율로.
    폭이 없는 칸은 선언된 비율의 평균, 아무도 없으면 같은 폭. 표 폭에 맞추는 것은 `Fit_columns`."""
    _given = [_c["width"] for _c in columns if type(_c["width"]) is int]
    _mean = sum(_given) / len(_given) if _given else 1
    for _at, _c in enumerate(columns):
        if _c["width"] == CONTENT:
            view.header().setSectionResizeMode(_at, QHeaderView.ResizeMode.ResizeToContents)
            continue
        _weight = _c["width"] if _c["width"] is not None else _mean
        view.setColumnWidth(_at, max(_MIN_WIDTH, round(_weight / _mean * _UNIT)))


def Fit_columns(view: QTreeView) -> None:
    """보이는 비율 칸 폭의 합이 표 폭에서 보이는 내용 맞춤 칸을 뺀 폭이 되게 지금 폭의 비율대로 나눔. 자투리는 마지막 보이는
    비율 칸."""
    _visible = Shown_columns(view)
    _shown = [_c for _c in _visible if not Is_content(view, _c)]
    _total = view.viewport().width() - sum(view.columnWidth(_c) for _c in _visible if Is_content(view, _c))
    _now = [view.columnWidth(_c) for _c in _shown]
    if not _shown or _total <= 0 or sum(_now) <= 0:
        return
    _scale = _total / sum(_now)
    _used = 0
    for _c, _w in zip(_shown[:-1], _now[:-1]):
        _w = max(_MIN_WIDTH, round(_w * _scale))
        view.setColumnWidth(_c, _w)
        _used += _w
    view.setColumnWidth(_shown[-1], max(_MIN_WIDTH, _total - _used))
