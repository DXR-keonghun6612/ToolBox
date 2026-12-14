"""build - yaml 을 `Config_Space` 로 읽어 `Node` 로 짓고 `Fill` 로 놓는 흐름. root 틀과 본문 배치, 묶음과 경로 찾기, link,
action, 나눠 쓴 파일, style, main 틀, 배치 간격, 짓는 차례, 실패 갈래.

입력 `tests/resource/builder/`
- `records.yaml` : popup root(`qt_QSplitter` 본문) - `records`(탭: 표, Section), `detail`(`file@./detail.yaml`),
  `canvas`(menu, context action, 제 style), link `pick`(`Pick_Popup`, 제목, args), root style
- `pick.yaml` : `Pick_Popup` 의 배치 - 제목, `box` 아래 `columns`(Choices_Check)
- `detail.yaml` : `items` 맵 하나 - `note`(qt_QLabel), `doc`(Tree_View)
- `main.yaml` : main root - link `pick`(제목 없음), `body`(`file@./detail.yaml`)
- `order.yaml` : `host` -> `Probe_Host`(제 adapter) -> `inner` -> `Probe_Leaf`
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
from ui_toolbox.component import COMPONENTS, Section, Table_View, Tree_View
from ui_toolbox.component.layout._adapter import Adapter
from ui_toolbox.frame import PAGES
from ui_toolbox.frame._main import Main
from ui_toolbox.frame._popup import Popup
from ui_toolbox.style._style import Space, Tokens

_RESOURCE = Path(__file__).parents[1] / "resource" / "builder"


@PAGES.Register("Pick_Popup")
class Pick_Popup(Popup):
    """자기 yaml(`pick.yaml`)로 스스로 채우는 popup page."""

    def __init__(self, modal: bool = False, result: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(modal=modal, result=result, parent=parent)
        _space = Config_Space()
        _space.Load(_RESOURCE / "pick.yaml")
        Fill(self, Node.From_dict(_space.Get()))


@COMPONENTS.Register("Probe_Leaf")
class Probe_Leaf(QWidget):
    """생성자가 받은 부모를 남김."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.born_parent = parent


class Probe_Adapter(Adapter):
    """넣을 때 자식이 이미 채워졌는지 남김."""

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.seen.append((title, child.findChild(Probe_Leaf) is not None))


@COMPONENTS.Register("Probe_Host")
class Probe_Host(QWidget):
    """제 adapter 로 자식을 받음."""

    ADAPTER = Probe_Adapter

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.seen: list[tuple[str, bool]] = []


def _page(file: str, at: str = "", widget: QWidget | None = None, space: dict | None = None) -> QWidget:
    """yaml 을 읽어(소비처와 같은 길) `widget` 에 채움. 비면 빈 Popup."""
    _meta_space = Config_Space()
    _meta_space.Load(_RESOURCE / file)
    _w = Popup() if widget is None else widget
    Fill(_w, Node.From_dict(_meta_space.Get(at)), space=space)
    return _w


def test_build_flow():
    _page_ = _page("records.yaml")

    # step : root - 창 제목, 본문 배치(layout)
    assert _page_.windowTitle() == "Records", "root: window title"
    assert isinstance(_page_.body.layout().itemAt(0).widget(), QSplitter), "root: layout widget held in the body"

    # step : 묶음과 경로 - items 묶음, find 가 segment 마다 items 로
    _records = _page_.items.records
    assert isinstance(_records, QTabWidget) and _records.objectName() == "records", "names: layout widget itself"
    assert _page_.items.Find("records.list.table") is _records.items.list.items.table, "find: same object as names"
    assert isinstance(_page_.items.Find("records.list.table"), Table_View), "find: third segment"
    assert _page_.items.Find("canvas.size").text() == "same name as a Qt method", "names: no clash with Qt names"

    # step : 배치 - 탭 글자, QLayout 인자, Section 제목
    assert [_records.tabText(_i) for _i in range(_records.count())] == ["list", "Side view"], "layout: tab text"
    assert _records.items.list.layout().spacing() == 3, "layout: QLayout constructor args"
    _side = _records.items.side
    assert isinstance(_side, Section) and _side.Title() == "Memo", "layout: section title"

    # step : 나눠 쓴 파일 - file@ 은 그것을 적은 파일의 폴더 기준
    assert _page_.items.Find("detail.note").text() == "detail", "file: note"
    assert isinstance(_page_.items.Find("detail.doc"), Tree_View), "file: doc"

    # step : link - PAGES 의 page 를 args 로 지음, 속은 page 의 yaml, 배치에 안 듦, 창 꼴, link title 이 덮음
    _pick = _page_.link.pick
    assert isinstance(_pick, Pick_Popup) and _pick.Is_blocking(), "link: page built with its args"
    assert _pick.isWindow() and _pick.parent() is _page_, "link: window under its node"
    assert _pick.items.Find("box.columns").Value() == [], "link: filled from its own yaml"
    assert _pick.windowTitle() == "Pick from records", "link: title over the page's own"

    # step : action - menu 의 하위 메뉴, context, 묶음
    _canvas = _page_.items.canvas
    _open = _canvas.action.open
    assert _open.text() == "Open" and _open.shortcut().toString() == "Ctrl+O", "action: title, args"
    assert _canvas.layout().menuBar() is not None, "action: menu bar"
    assert _canvas.contextMenuPolicy() == Qt.ContextMenuPolicy.ActionsContextMenu, "action: context policy"
    assert _canvas.action.export in _canvas.actions(), "action: attached to context"

    # step : style - root 와 제 style 이 있는 node 에 시트, node key 는 #key
    assert "Table_View { font-size: 12px; }" in _page_.styleSheet(), "style: class name kept"
    assert "#records #table { color: red; }" in _page_.styleSheet(), "style: keys in a descendant selector"
    assert "#save { min-width: 80px; }" in _canvas.styleSheet(), "style: node style"
    assert "Table_View" in _canvas.styleSheet(), "style: inherits from above"
    assert "Table_View" not in _pick.styleSheet(), "style: no sheet from the parent build on a link page"
    assert _records.styleSheet() == "", "style: no sheet without own style"

    # step : main 틀 - central widget 에 채움, 묶음과 창 제목은 창에
    _main = _page("main.yaml", widget=Main())
    assert _main.windowTitle() == "From file", "main: window title on the window"
    assert _main.items.Find("body.note").text() == "detail", "main: names on the window"
    assert _main.centralWidget().isAncestorOf(_main.items.body), "main: filled in the central widget"
    assert _main.link.pick.windowTitle() == "Pick columns", "main: link without title keeps the page's own"

    # step : 배치 간격 - 기본 토큰. page 바깥은 page_padding, builder 배치는 box_padding 과 gap, args 의 값은 그대로
    assert _page_.layout().contentsMargins().left() == 6, "space: popup's own layout"
    assert _page_.body.layout().contentsMargins().left() == 0, "space: popup body"
    assert _main.centralWidget().layout().contentsMargins().left() == 6, "space: main central layout"
    assert _page_.items.detail.layout().spacing() == 4, "space: gap on a builder layout"
    assert _records.items.list.layout().spacing() == 3, "space: spacing in args kept"

    # step : 배치 간격 - 덮은 토큰
    _wide = _page("records.yaml", space=Space(Tokens(page_padding=10, gap=9)))
    assert _wide.layout().contentsMargins().left() == 10, "space: page_padding from tokens"
    assert _wide.items.detail.layout().spacing() == 9, "space: gap from tokens"

    # step : 짓는 차례 - 부모를 주며 생성, 채운 뒤 넣음
    _probe = _page("order.yaml").items.Find("host.probe")
    _inner = _probe.items.inner
    assert _inner.items.leaf.born_parent is _inner, "order: parent known at construction"
    assert _probe.seen == [("inner", True)], "order: host gets a filled child"


#: `bad.yaml` 의 경우 -> 나야 할 실패.
_BAD = {
    "root_object_type": ValueError, "layout_not_a_layout": TypeError,
    "items_without_layout": ValueError, "component_under_root": ValueError,
    "unknown_field": TypeError, "args_type": TypeError, "unregistered": KeyError, "not_in_pyside": KeyError,
    "child_without_object_type": ValueError, "layout_on_non_window": ValueError, "parent_in_args": ValueError,
    "constructor_args": TypeError,
    "names_method": KeyError, "leading_underscore": ValueError, "items_on_leaf": ValueError,
    "link_not_a_page": KeyError, "link_frame": KeyError, "link_with_layout": ValueError,
    "unknown_place": ValueError, "duplicate_action": KeyError, "menu_bar_without_layout": TypeError,
    "selector_key_and_class": KeyError,
}


def test_build_fail_flow():
    # step : 틀 - Main, Popup 하위가 아닌 위젯
    with pytest.raises(TypeError):
        Fill(QWidget(), Node())
        pytest.fail("frame: a plain widget")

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
        _page_.items.Find("records.nothing")
    with pytest.raises(KeyError):
        _page_.items.Find("records.list.table.inner")
