"""table CSV 내보내기 - 칸 선택 대화상자, 저장 대화상자, 파일 쓰기.

- 머리글은 칸 이름, 값은 표에 보이는 글자 - 사람이 본 것과 같은 파일
- 엑셀이 한글을 바로 읽게 BOM 을 붙임(`utf-8-sig`)
"""

from __future__ import annotations

import csv
from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QMessageBox, QVBoxLayout, QWidget

from ._column import Check_names
from ._model import Table_model

__all__ = ["EXPORT", "Column_pick", "Export", "Pick_columns", "Write_csv"]

#: 메뉴 · 대화상자 제목.
EXPORT = "CSV 내보내기"


class Column_pick(QDialog):
    """내보낼 칸 선택 - 칸마다 체크, 처음엔 다 켬. 하나도 선택 안 하면 확인이 꺼짐."""

    def __init__(self, names: list[str], count: int, parent: QWidget) -> None:
        """Args:
        names: 후보 칸 이름 - 표 차례.
        count: 내보낼 행 수 - 제목에만.
        parent: 부모 위젯.
        """
        super().__init__(parent)
        self.setWindowTitle(f"{EXPORT} - {count} 행, 칸 선택")
        _lay = QVBoxLayout(self)
        self._boxes = [QCheckBox(_n) for _n in names]
        for _b in self._boxes:
            _b.setChecked(True)
            _b.toggled.connect(self._sync)
            _lay.addWidget(_b)
        _row = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        _row.accepted.connect(self.accept)
        _row.rejected.connect(self.reject)
        _lay.addWidget(_row)
        self._ok = _row.button(QDialogButtonBox.StandardButton.Ok)

    def names(self) -> list[str]:
        """선택한 칸 이름 - 표 차례."""
        return [_b.text() for _b in self._boxes if _b.isChecked()]

    def _sync(self, *_args) -> None:
        self._ok.setEnabled(bool(self.names()))


def Pick_columns(model: Table_model, names: list[str] | None, shown: list[int]) -> list[int]:
    """쓸 칸 자리 - 이름을 주면 그 칸들을 표 차례로, 안 주면 보이는 칸 `shown`.

    Raises:
        KeyError: 없는 칸 이름일 때.
    """
    if names is None:
        return shown
    _titles = model.titles()
    Check_names(_titles, names)
    return [_c for _c, _t in enumerate(_titles) if _t in names]


def Write_csv(model: Table_model, path: str | Path, at: list[int], columns: list[int]) -> int:
    """원본 자리 `at` 의 행에서 칸 자리 `columns` 를 csv 로 쓰고 쓴 행 수를 냄.

    Raises:
        OSError: 못 씀.
    """
    _titles = model.titles()
    with open(path, "w", newline="", encoding="utf-8-sig") as _f:
        _out = csv.writer(_f)
        _out.writerow([_titles[_c] for _c in columns])
        for _row in at:
            _line = model.line(_row)
            _out.writerow([_line[_c] for _c in columns])
    return len(at)


def Export(parent: QWidget, model: Table_model, at: list[int], shown: list[int]) -> None:
    """칸 선택 -> 저장 대화상자 -> csv. 못 쓰면 경고 창.

    Args:
        at: 내보낼 원본 자리 - 거르기 · 정렬이 걸린 그대로.
        shown: 후보 칸 자리 - 보이는 칸.
    """
    _titles = model.titles()
    _pick = Column_pick([_titles[_c] for _c in shown], len(at), parent)
    if not _pick.exec():
        return
    _path, _ = QFileDialog.getSaveFileName(parent, EXPORT, "table.csv", "CSV (*.csv)")
    if not _path:
        return
    _names = set(_pick.names())
    try:
        Write_csv(model, _path, at, [_c for _c in shown if _titles[_c] in _names])
    except OSError as _e:
        QMessageBox.warning(parent, EXPORT, f"못 썼습니다.\n\n{_e}")
