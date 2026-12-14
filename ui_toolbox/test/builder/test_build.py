"""build - yaml 을 `Config_Space` 로 읽어 `Node` 로 짓고 `Fill` 로 놓는 흐름. root 틀과 본문 배치, 묶음과 경로 찾기, link,
action, 나눠 쓴 파일, 영역 이름, style, main 틀, 짓는 차례, 실패 갈래.

입력 `test/resource/builder/`
- `records.yaml` : 빈 위젯 root(`qt_QSplitter` 본문) - `records`(탭: 표, Section), `detail`(`file@./detail.yaml`),
  `canvas`(menu, context action, 제 style), link `pick`(Popup), root style
- `detail.yaml` : `items` 맵 하나 - `note`(qt_QLabel), `doc`(Tree_view, `open: {path: pick}`)
- `main.yaml` : `Main` root - link `pick`, `body`(`file@./detail.yaml`)
- `order.yaml` : `host` -> `Probe_host`(제 adapter) -> `inner` -> `Probe_leaf`
- `bad.yaml` : 실패 경우 - key 가 경우 이름, 값이 root node
- `missing_file.yaml` : 없는 파일을 `file@` 로 가리킴
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QTabWidget, QWidget
from python_toolbox.config import Config_Space

from ui_toolbox.builder import Fill, Node
from ui_toolbox.component import Section, Table_view, Tree_view, register
from ui_toolbox.component.layout._adapter import Adapter
from ui_toolbox.page._main import Main
from ui_toolbox.page._popup import Popup

_RESOURCE = Path(__file__).parents[1] / "resource" / "builder"


@register
class Probe_leaf(QWidget):
    """생성자가 받은 부모를 남김."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.born_parent = parent


class Probe_adapter(Adapter):
    """넣을 때 자식이 이미 채워졌는지 남김."""

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.seen.append((title, child.findChild(Probe_leaf) is not None))


@register
class Probe_host(QWidget):
    """제 adapter 로 자식을 받음."""

    ADAPTER = Probe_adapter

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.seen: list[tuple[str, bool]] = []


def _page(file: str, at: str = "", widget: QWidget | None = None) -> QWidget:
    """yaml 을 읽어(소비처와 같은 길) `widget` 에 채움. 비면 빈 QWidget."""
    _space = Config_Space()
    _space.Load(_RESOURCE / file)
    _w = QWidget() if widget is None else widget
    Fill(_w, Node.From_dict(_space.Get(at)))
    return _w


def test_build_flow():
    _page_ = _page("records.yaml")

    # step : root - 창 제목, 본문 배치(layout)
    assert _page_.windowTitle() == "Records", "root: window title"
    assert isinstance(_page_.layout().itemAt(0).widget(), QSplitter), "root: layout widget held inside"

    # step : 묶음과 경로 - items 묶음, find 가 segment 마다 items 로
    _records = _page_.items.records
    assert isinstance(_records, QTabWidget) and _records.objectName() == "records", "names: layout widget itself"
    assert _page_.items.find("records.list.table") is _records.items.list.items.table, "find: same object as names"
    assert isinstance(_page_.items.find("records.list.table"), Table_view), "find: third segment"
    assert _page_.items.find("canvas.size").text() == "same name as a Qt method", "names: no clash with Qt names"

    # step : 배치 - 탭 글자, QLayout 인자, Section 제목
    assert [_records.tabText(_i) for _i in range(_records.count())] == ["list", "Side view"], "layout: tab text"
    assert _records.items.list.layout().spacing() == 3, "layout: QLayout constructor args"
    _side = _records.items.side
    assert isinstance(_side, Section) and _side.title() == "Memo", "layout: section title"

    # step : 나눠 쓴 파일 - file@ 은 그것을 적은 파일의 폴더 기준
    assert _page_.items.find("detail.note").text() == "detail", "file: note"
    assert isinstance(_page_.items.find("detail.doc"), Tree_view), "file: doc"

    # step : link - 틀을 args 로 지어 body 에 layout, 배치에 안 듦, 창 꼴
    _pick = _page_.link.pick
    assert isinstance(_pick, Popup) and _pick.is_blocking(), "link: window built with its args"
    assert _pick.isWindow() and _pick.parent() is _page_, "link: window under its node"
    assert _pick.windowTitle() == "Pick columns" and _pick.items.columns.value() == [], "link: title, names"

    # step : action - menu 의 하위 메뉴, context, 묶음
    _canvas = _page_.items.canvas
    _open = _canvas.action.open
    assert _open.text() == "Open" and _open.shortcut().toString() == "Ctrl+O", "action: title, args"
    assert _canvas.layout().menuBar() is not None, "action: menu bar"
    assert _canvas.contextMenuPolicy() == Qt.ContextMenuPolicy.ActionsContextMenu, "action: context policy"
    assert _canvas.action.export in _canvas.actions(), "action: attached to context"

    # step : style - root 와 제 style 이 있는 node 에 시트, node key 는 #key
    assert "Table_view { font-size: 12px; }" in _page_.styleSheet(), "style: class name kept"
    assert "#records #table { color: red; }" in _page_.styleSheet(), "style: keys in a descendant selector"
    assert "#save { min-width: 80px; }" in _canvas.styleSheet(), "style: node style"
    assert "Table_view" in _canvas.styleSheet(), "style: inherits from above"
    assert _pick.styleSheet() == _page_.styleSheet(), "style: popup is a window - gets what it receives"
    assert _records.styleSheet() == "", "style: no sheet without own style"

    # step : main 틀 - central widget 에 채움, 묶음과 창 제목은 창에
    _main = _page("main.yaml", widget=Main())
    assert _main.windowTitle() == "From file", "main: window title on the window"
    assert _main.items.find("body.note").text() == "detail", "main: names on the window"
    assert _main.centralWidget().isAncestorOf(_main.items.body), "main: filled in the central widget"

    # step : 짓는 차례 - 부모를 주며 생성, 채운 뒤 넣음
    _probe = _page("order.yaml").items.find("host.probe")
    _inner = _probe.items.inner
    assert _inner.items.leaf.born_parent is _inner, "order: parent known at construction"
    assert _probe.seen == [("inner", True)], "order: host gets a filled child"


#: `bad.yaml` 의 경우 -> 나야 할 실패.
_BAD = {
    "no_object_type": ValueError, "not_the_window": TypeError, "layout_not_a_layout": TypeError,
    "items_without_layout": ValueError, "component_under_root": ValueError,
    "unknown_field": TypeError, "args_type": TypeError, "unregistered": KeyError, "not_in_pyside": KeyError,
    "child_without_object_type": ValueError, "layout_on_non_window": ValueError, "parent_in_args": ValueError,
    "constructor_args": TypeError,
    "names_method": KeyError, "leading_underscore": ValueError, "items_on_leaf": ValueError,
    "link_not_a_window": TypeError, "layout_without_body": TypeError,
    "unknown_region": KeyError, "sibling_link": KeyError,
    "unknown_place": ValueError, "duplicate_action": KeyError, "menu_bar_without_layout": TypeError,
    "selector_key_and_class": KeyError,
}


def test_build_fail_flow():
    # step : bad.yaml 의 경우마다 - 그 실패
    for _case, _error in _BAD.items():
        with pytest.raises(_error):
            _page("bad.yaml", _case)
            pytest.fail(f"{_case}: expected {_error.__name__}")

    # step : 없는 파일 - 읽을 때 실패
    with pytest.raises(FileNotFoundError):
        _page("missing_file.yaml")


def test_find_flow():
    _page_ = _page("records.yaml")

    # step : 실패 - 없는 key, 중간 segment 가 container 아님
    with pytest.raises(KeyError):
        _page_.items.find("records.nothing")
    with pytest.raises(KeyError):
        _page_.items.find("records.list.table.inner")
