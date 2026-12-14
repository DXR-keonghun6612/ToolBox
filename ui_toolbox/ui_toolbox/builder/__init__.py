"""builder - config node 를 읽어 짓고 놓는 차례. 읽기는 `_node`, 찾기와 짓기는 `_make`, Qt 상자의 adapter 는 `_qt`,
놓기와 접기는 `_place`, 묶음은 `_names`, style 은 `_sheet`.

- 파일을 모름 - 나눠 쓰기는 `Config_Space` 의 `file@`
- link page 에는 시트를 안 걺 - 그 page 의 시트를 덮게 됨. 부모 style 은 Qt 부모 시트 상속으로 닿음
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from ..component.layout._adapter import Adapter
from ..frame._main import Main
from ..frame._popup import Popup
from ..style._sheet import Cascade, Key_names, Sheet
from ..style._style import TOKENS, Space
from ._make import Adapter_of, Find, Find_at, Find_page, Install, Is_class, Make, Make_menu
from ._names import Names
from ._node import ROOT, Action, Check_node, Node
from ._place import Bar, Put
from ._qt import Layout_Adapter

__all__ = ["Fill", "Find", "Names", "Node"]


def _attach(owner: object, key: str, value: object, where: str) -> None:
    """`owner.key = value`.

    Raises:
        KeyError: 이미 있는 이름(Qt 메서드 등)과 겹칠 때.
    """
    if hasattr(owner, key):
        raise KeyError(f"{where}: {key!r} clashes with a {type(owner).__name__} name")
    setattr(owner, key, value)


def _container_only(node: Node, where: str) -> None:
    """container 가 아닌 node 에 `items`, `link`, `action` 이 없나.

    Raises:
        ValueError: 있을 때.
    """
    _only = [_f for _f in ("items", "link", "action") if getattr(node, _f)]
    if _only:
        raise ValueError(f"{where}: {_only} need a layout class - got {node.object_type!r}")


# ── 짓기 ──────────────────────────────────────────────────────────────────────
class _Build:
    """한 번 짓는 동안의 상태 - 시트를 걸 자리, 모든 node key, 배치 간격.

    시트는 root 와 제 `style` 이 있는 node 에만.
    """

    def __init__(self, space: dict[str, int]) -> None:
        self.sheets: list[tuple[QWidget, dict]] = []
        self.keys: set[str] = set()
        self.space = space

    def Fill(
        self, widget: QWidget, holder: QWidget, adapter: type[Adapter], node: Node, style: dict, where: str,
        window: bool,
    ) -> None:
        """container 하나를 채움 - `style` -> `link` -> `action` -> `items`.

        Args:
            widget: 묶음, style, 창 제목이 붙는 위젯.
            holder: 자식을 받는 위젯 - 보통 `widget`, root 에서는 그 안의 것일 수 있음.
            adapter: `holder` 의 adapter.
            window: root 인가 - 시트와 창 제목을 늘 붙임.
        """
        _style = Cascade(style, node.style, where) if node.style else style
        if window or node.style:
            self.sheets.append((widget, _style))
        if window and node.title:
            widget.setWindowTitle(node.title)
        for _attr in ("items", "link", "action"):
            _attach(widget, _attr, Names(), where)

        for _key_, _sub in node.link.items():
            self.Link(widget, _key_, _sub, f"{where}.link")
        for _at, _tree in node.action.items():
            self.Action(widget, holder, adapter, _at, _tree, f"{where}.action")
        for _key_, _sub in node.items.items():
            self.Item(widget, holder, adapter, _key_, _sub, _style, f"{where}.items")

    def Item(
        self, owner: QWidget, holder: QWidget, adapter: type[Adapter], key: str, sub: Node, style: dict, where: str,
    ) -> None:
        """배치에 드는 node 하나 - 부모를 주며 생성, 채움, 부모의 adapter 로 넣기."""
        _where = f"{where}.{key}"
        _cls = Find_at(sub.object_type, _where)
        _own = Adapter_of(_cls)
        _child = Make(_cls, sub.args, _where, holder)
        if _own is not None and issubclass(_own, Layout_Adapter):
            _own.Space(_child, self.space["box_padding"], self.space["gap"], sub.args)
        owner.items.Put(key, _child, _where)
        _child.setObjectName(key)
        self.keys.add(key)
        if _own is not None:
            self.Fill(_child, _child, _own, sub, style, _where, window=False)
        else:
            _container_only(sub, _where)
            if sub.style:
                self.sheets.append((_child, Cascade(style, sub.style, _where)))
        Put(holder, adapter, _child, sub.title if sub.title is not None else key, sub.place, _where)

    def Link(self, owner: QWidget, key: str, sub: Node, where: str) -> None:
        """배치에 안 드는 node 하나 - `PAGES` 의 popup page 를 `args` 로 지음. 칸은 `Check_node` 가 검사함.

        Qt 부모는 link 를 적은 node. `title` 을 적으면 page 의 창 제목을 덮음.
        """
        _where = f"{where}.{key}"
        _pop = Make(Find_page(sub.object_type, _where), sub.args, _where, None)
        _pop.setParent(owner, _pop.windowFlags())          # 창 꼴을 지킴 - 부모 배치에 안 듦
        _pop.setObjectName(key)
        owner.link.Put(key, _pop, _where)
        self.keys.add(key)
        if sub.title is not None:
            _pop.setWindowTitle(sub.title)

    def Action(
        self, owner: QWidget, holder: QWidget, adapter: type[Adapter], at: str, tree: dict[str, Action], where: str,
    ) -> None:
        """action 첫 단 하나 - 붙는 자리. 자리 이름은 `Check_node` 가 검사함."""
        if at == "menu":
            _host = Bar(holder, adapter, where.rsplit(".", 1)[0])
        else:
            owner.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
            _host = owner
        Make_menu(owner, _host, tree, f"{where}.{at}")

    def Apply(self) -> None:
        """다 지은 뒤 - 시트를 걺. 모든 key 를 안 뒤라 여기서.

        Raises:
            KeyError: style selector 의 맨 이름이 node key 이면서 클래스 이름일 때.
        """
        for _w, _style in self.sheets:
            for _name in sorted(Key_names(_style, self.keys)):
                if Is_class(_name):
                    raise KeyError(f"style selector {_name!r} is both a node key and a class name")
        for _w, _style in self.sheets:
            _w.setStyleSheet(Sheet(_style, self.keys))


def Fill(widget: QWidget, config: Node, style: dict | None = None, space: dict[str, int] | None = None) -> None:
    """root node 를 이미 지은 page 에 채움. 본문은 `Main` 이면 central widget, `Popup` 이면 `body`.

    묶음, 창 제목, style 은 page(창)에. root 의 `args` 는 안 씀 - page 는 소비처가 지음.
    `page_padding` 은 page 바깥 배치(`Popup` 자기 배치, `Main` central widget 배치), `box_padding`, `gap` 은 builder 가
    짓는 Qt 배치에.

    Args:
        widget: root 위젯 - `Main` 이나 `Popup` 을 상속한 page.
        config: root node - `object_type` 없음.
        style: 위에서 받는 style - 공통 style. 비면 없음.
        space: 배치 가장자리, 간격 - `Space(tokens)`. 비면 기본 토큰.

    Raises:
        TypeError: `Node` 가 아닐 때, `widget` 이 `Main`, `Popup` 하위가 아닐 때, 생성자가 인자를 안 받을 때.
        ValueError: `Check_node` 와 같음, `layout` 없이 `items` 나 `action`, root items 에 container 가 아닌 것.
        KeyError: 없는 이름, 겹치는 key 일 때.
    """
    Check_node(config)
    if not isinstance(widget, (Main, Popup)):
        raise TypeError(f"{ROOT}: the page must be a Main or Popup - got a {type(widget).__name__}")
    for _k, _sub in config.items.items():
        _where = f"{ROOT}.items.{_k}"
        if Adapter_of(Find_at(_sub.object_type, _where)) is None:
            raise ValueError(f"{_where}: root items must be containers - got {_sub.object_type!r}")
    if isinstance(widget, Main):                            # 제 layout 이 있음 - central widget 에 채움
        _body = QWidget()
        widget.setCentralWidget(_body)
    else:
        _body = widget.body
    if config.layout:
        _holder, _adapter = Install(_body, Find_at(config.layout, f"{ROOT}.layout"), {}, f"{ROOT}.layout")
    elif config.items or config.action:
        raise ValueError(f"{ROOT}: items, action need a layout")
    else:
        _holder, _adapter = _body, Adapter
    _space = Space(TOKENS) if space is None else space
    if isinstance(widget, Popup):
        Layout_Adapter.Space(widget, _space["page_padding"], _space["gap"], {})     # body 와 확인 / 취소 줄
        if _body.layout() is not None:
            Layout_Adapter.Space(_body, _space["box_padding"], _space["gap"], {})
    elif _body.layout() is not None:
        Layout_Adapter.Space(_body, _space["page_padding"], _space["gap"], {})
    _job = _Build(_space)
    _job.Fill(widget, _holder, _adapter, config, dict(style or {}), ROOT, window=True)
    _job.Apply()
