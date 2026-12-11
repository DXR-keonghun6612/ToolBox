"""table 보기 - 거르기 줄 + 표. 머리글이 분명한 행 dict 목록(CSV 꼴)을 칸 선언대로. JSON 꼴 문서는 tree.

칸 선언은 config 가 줌 - 데이터가 안 듦. 머리글 글자는 칸 이름. 칸 편집은 Qt 기본 편집기, `editable` 기본 거짓.
파일을 안 읽음 - 받은 것을 쓸 꼴로 바꾸는 것은 page.

여럿 선택 - Ctrl 로 하나씩, Shift 로 구간. 선택한 자리들은 `selection`, 마지막에 짚은 하나는 `current`.

`open` - 표 설정에 붙으면 선택한 행이 바뀔 때 그 행 dict 를, 칸에 붙으면 그 칸을 더블클릭할 때 그 칸 값을
`open_requested(영역, 보낼 것)` 로 냄. 영역에 넘기는 것은 page.

행 위 오른쪽 클릭이 메뉴 `menu` - 항목은 소비처가 넣고 뺌, 비면 안 뜸. `export_action`(`CSV 내보내기`)도 그 항목 하나.
CSV 는 선택한 행을, 선택한 것이 없으면 보이는 행 전부. 칸은 보이는 칸. 내보내기 자체는 `_export`.

칸 폭은 `_header` - 표 폭, 내용 맞춤 칸 폭이 바뀔 때 다시 맞춤. 숨긴 칸(`set_hidden`)은 나눔에서 빠짐. 내용 맞춤이 재는 행은
model 이 보이는 행(거르기, 정렬 뒤) - 걸러진 행은 안 잼. 몇 행을 잴지는 `fit_rows`.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QItemSelection, QItemSelectionModel, QModelIndex, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QMenu,
    QPushButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from ._column import Check_names
from ._export import EXPORT, Export, Pick_columns, Write_csv
from ._header import Fit_columns, Is_content, Shown_columns, Size_columns
from ._model import Table_model

__all__ = ["Table_view"]


class Table_view(QWidget):
    """CSV 꼴 행 목록 하나.

    Attributes:
        selected: 마지막에 짚은 행의 원본 자리. 선택한 것이 없으면 `-1`
        double_clicked: 칸 더블클릭. `(원본 자리, 칸 이름)`. 편집 칸도 냄 - 거르는 것은 소비처
        open_requested: `(영역 이름, 보낼 것)`. 행 dict 또는 칸 값
        edited: 사람이 칸 값을 바꿈(편집, 체크). `(원본 자리, 칸 이름, 새 값)`
        menu: 행 위 오른쪽 클릭 메뉴 - 소비처가 항목을 넣고 뺌
        export_action: `menu` 의 `CSV 내보내기`
    """

    selected       = Signal(int)
    double_clicked = Signal(int, str)
    open_requested = Signal(str, object)
    edited         = Signal(int, str, object)

    def __init__(self, columns: list[dict], open: str | None = None, filterable: bool = True, fit_rows: int = 1000,
                 parent: QWidget | None = None) -> None:
        """Args:
        columns: 칸 선언. 칸의 `open` 은 더블클릭에 그 칸 값을 냄.
        open: 선택한 행 dict 를 보낼 영역 이름. 비면 안 냄.
        filterable: 거르기 줄을 붙이나.
        fit_rows: 내용 맞춤 칸이 잴 행 수 - 보이는 차례의 앞에서. `0` 은 화면에 든 행만, `-1` 은 보이는 행 전부.
        parent: 부모 위젯.

        Raises:
            TypeError: `fit_rows` 가 정수가 아닐 때.
            ValueError: `fit_rows` 가 `-1` 보다 작을 때.
        """
        if type(fit_rows) is not int:
            raise TypeError(f"fit_rows must be int - got {fit_rows!r}")
        if fit_rows < -1:
            raise ValueError(f"fit_rows must be -1 or more - got {fit_rows}")
        super().__init__(parent)
        self._open = open
        self._model = Table_model(columns, self)

        self._view = QTreeView()
        self._view.setModel(self._model)
        self._view.setRootIsDecorated(False)            # 평평한 목록 - 펼침 표시 없음
        self._view.setUniformRowHeights(True)           # 수만 행 - 행 높이를 한 번만 잼
        self._view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        _header = self._view.header()
        _header.setSectionsClickable(True)              # 정렬은 Qt 가 아니라 model 의 사슬
        _header.sectionClicked.connect(self._on_header)
        _header.setStretchLastSection(False)            # 마지막 칸 폭은 맞추기가 정함
        _header.setResizeContentsPrecision(fit_rows)
        self._refit = QTimer(self)
        self._refit.setSingleShot(True)
        self._refit.timeout.connect(lambda: Fit_columns(self._view))
        _header.sectionResized.connect(self._on_section_resized)
        self._view.viewport().installEventFilter(self)
        Size_columns(self._view, self._model.columns())
        Fit_columns(self._view)

        self.menu = QMenu(self)
        self.export_action = self.menu.addAction(EXPORT)
        self.export_action.triggered.connect(self._on_export)
        self.menu.aboutToShow.connect(self._sync_export)

        _lay = QVBoxLayout(self)
        _lay.setContentsMargins(0, 0, 0, 0)
        self._filter: QLineEdit | None = None
        if filterable:
            _lay.addLayout(self._build_filter())
        _lay.addWidget(self._view, stretch=1)

        self._view.selectionModel().selectionChanged.connect(self._on_selection)
        self._view.doubleClicked.connect(self._on_double)
        self._model.edited.connect(self.edited.emit)

    def _build_filter(self) -> QHBoxLayout:
        """거르기 줄 - 아무 칸이나 품으면 남김. 옆의 `초기화` 가 거르기와 정렬을 풂."""
        self._filter = QLineEdit()
        self._filter.setPlaceholderText("필터링 (* 여러 자, ? 한 자)")
        self._filter.setClearButtonEnabled(True)
        self._filter.textChanged.connect(self._model.filter)
        _reset = QPushButton("초기화")
        _reset.setToolTip("필터링과 정렬을 풀어 원본 순서로")
        _reset.clicked.connect(self.reset)
        _row = QHBoxLayout()
        _row.setContentsMargins(0, 0, 0, 0)
        _row.addWidget(self._filter, stretch=1)
        _row.addWidget(_reset)
        return _row

    # ── 데이터 ────────────────────────────────────────────────────────────────
    def set_rows(self, rows: list[dict]) -> None:
        """행 전체를 갈아끼움. 선택이 풀림. 신호 안 냄."""
        self._model.set_rows(rows)

    def update_rows(self, changes: dict[int, dict]) -> None:
        """원본 자리 -> 새 행으로 갈아끼움. 선택은 원본 행을 따라감. 신호 안 냄.

        Raises:
            IndexError: 없는 원본 자리.
            TypeError, ValueError: 값이 칸 타입과 어긋날 때 - 하나도 안 바꿈.
        """
        self._model.update_rows(changes)

    def extend(self, rows: list[dict]) -> None:
        """행을 끝에 붙임. 리셋이 없어 선택이 안 풀림. 신호 안 냄."""
        self._model.extend(rows)

    def rows(self) -> list[dict]:
        """원본 순서의 행들 (사본)."""
        return self._model.rows()

    def reset(self) -> None:
        """거르기와 정렬을 풀어 원본 순서로."""
        if self._filter is not None:
            self._filter.clear()                    # textChanged 가 model 의 거르기를 비움
        self._model.sort(-1)

    def regions(self) -> set[str]:
        """`open_requested` 가 낼 수 있는 영역 이름 - 표의 `open`, 칸의 `open`."""
        _out = {_c["open"] for _c in self._model.columns() if _c["open"] is not None}
        if self._open is not None:
            _out.add(self._open)
        return _out

    # ── 선택 ──────────────────────────────────────────────────────────────────
    def current(self) -> int:
        """마지막에 짚은 행의 원본 자리. 없으면 `-1`. 여럿을 선택해도 하나."""
        _index = self._view.currentIndex()
        return self._model.source(_index.row()) if _index.isValid() else -1

    def selection(self) -> list[int]:
        """선택한 행들의 원본 자리. 보이는 순서. 없으면 빈 목록."""
        _shown = sorted({_i.row() for _i in self._view.selectionModel().selectedRows()})
        return [self._model.source(_r) for _r in _shown]

    def shown_rows(self) -> list[int]:
        """보이는 행 전부의 원본 자리. 거르기 · 정렬이 걸린 그대로."""
        return [self._model.source(_r) for _r in range(self._model.rowCount())]

    def select(self, at: int) -> None:
        """그 원본 자리의 행 하나를 선택 - `select_rows([at])`."""
        self.select_rows([at])

    def select_rows(self, ats: list[int], notify: bool = True) -> None:
        """원본 자리들의 행을 선택 - 앞의 선택은 풀림, 안 보이는 행은 건너뜀. 짚은 행은 첫 것(없으면 그대로).

        Args:
            notify: `selected`, `open_requested` 를 내나. 코드가 선택한 것을 되받지 않으려면 거짓.
        """
        _rows = [_r for _r in (self._model.shown(_at) for _at in ats) if _r >= 0]
        _last = self._model.columnCount() - 1
        _pick = QItemSelection()
        for _r in _rows:
            _pick.select(self._model.index(_r, 0), self._model.index(_r, _last))
        _was = self.blockSignals(not notify)
        _model = self._view.selectionModel()
        if _rows:
            _model.setCurrentIndex(self._model.index(_rows[0], 0), QItemSelectionModel.SelectionFlag.NoUpdate)
        _model.select(_pick, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.blockSignals(_was)

    # ── 사람의 조작 ───────────────────────────────────────────────────────────
    def _on_header(self, section: int) -> None:
        """머리글 클릭. Shift 면 다른 칸의 정렬을 둠."""
        _shift = QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier
        self._model.cycle(section, keep=bool(_shift))

    def _on_selection(self, *_args) -> None:
        _at = self.current()
        self.selected.emit(_at)
        if self._open is not None and _at >= 0:
            self.open_requested.emit(self._open, self._model.row(_at))

    def _on_double(self, index: QModelIndex) -> None:
        _at = self._model.source(index.row())
        _col = self._model.columns()[index.column()]
        self.double_clicked.emit(_at, _col["name"])
        if _col["open"] is not None:
            self.open_requested.emit(_col["open"], self._model.row(_at).get(_col["name"]))

    # ── 칸 숨기기, 폭 ─────────────────────────────────────────────────────────
    def set_hidden(self, names: set[str]) -> None:
        """그 이름의 칸을 숨기고 나머지는 보임. 보이는 칸이 표 폭을 나눔.

        Raises:
            KeyError: 없는 칸 이름일 때.
            ValueError: 칸을 다 숨길 때.
        """
        _titles = self._model.titles()
        Check_names(_titles, names)
        if set(_titles) <= set(names):
            raise ValueError("cannot hide every column")
        for _c, _t in enumerate(_titles):
            self._view.setColumnHidden(_c, _t in names)
        Fit_columns(self._view)

    def _on_section_resized(self, column: int, _old: int, _new: int) -> None:
        """내용 맞춤 칸의 폭이 바뀜(값, 거르기, 정렬) - 비율 칸이 남은 폭을 다시 나눔. 비율 칸의 바뀜은 안 받음 - 되부름 막음."""
        if Is_content(self._view, column):
            self._refit.start()   # 머리글이 칸을 다시 재는 도중에 정한 폭은 덮임 - 끝난 뒤에 한 번

    def eventFilter(self, watched, event) -> bool:
        if watched is self._view.viewport() and event.type() == QEvent.Type.Resize:
            Fit_columns(self._view)
        return super().eventFilter(watched, event)

    # ── 메뉴, CSV ─────────────────────────────────────────────────────────────
    def contextMenuEvent(self, event) -> None:
        """표 위 오른쪽 클릭 - `menu`. 거르기 줄 위, 항목이 없으면 안 뜸."""
        if not self._view.geometry().contains(event.pos()) or not self.menu.actions():
            return
        self.menu.exec(event.globalPos())

    def _export_rows(self) -> tuple[list[int], bool]:
        """내보낼 행의 원본 자리, 선택한 것인가. 선택한 것이 없으면 보이는 행 전부."""
        _chosen = self.selection()
        return (_chosen, True) if _chosen else (self.shown_rows(), False)

    def _sync_export(self) -> None:
        """메뉴가 뜨기 전 - `CSV 내보내기` 의 글자와 켜짐을 지금 행 수에."""
        _at, _chosen = self._export_rows()
        self.export_action.setText(f"{EXPORT} - {'선택한' if _chosen else '보이는'} {len(_at)} 행")
        self.export_action.setEnabled(bool(_at))

    def write_csv(self, path: str | Path, at: list[int] | None = None, columns: list[str] | None = None) -> int:
        """원본 자리 `at` 의 행을 csv 로 쓰고 쓴 행 수를 냄. 안 주면 보이는 행 전부.

        `columns` 는 쓸 칸 이름 - 표 차례로 씀. 안 주면 보이는 칸 전부.

        Raises:
            KeyError: 없는 칸 이름일 때.
            OSError: 못 씀.
        """
        _keep = Pick_columns(self._model, columns, Shown_columns(self._view))
        return Write_csv(self._model, path, self.shown_rows() if at is None else at, _keep)

    def _on_export(self) -> None:
        """칸 선택 -> 저장 대화상자 -> csv. 행은 거르기 · 정렬이 걸린 그대로, 칸은 보이는 칸."""
        Export(self, self._model, self._export_rows()[0], Shown_columns(self._view))
