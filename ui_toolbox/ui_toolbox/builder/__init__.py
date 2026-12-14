"""builder - config node 를 읽어 짓고 놓는 차례만 앎. 읽기는 `_node`, 찾기와 짓기는 `_make`, Qt 상자의 adapter 는 `_qt`,
놓기와 접기는 `_place`, 묶음은 `_names`, style 은 `_sheet`. Qt 클래스 이름을 모름.

page 틀(`Main`, `Popup`)을 상속한 소비처 page 가 `Fill` 을 씀.

node
- 칸은 아홉 - `object_type`, `title`, `layout`, `args`, `place`, `items`, `link`, `action`, `style`. `Node`(`Config`) 라
  모르는 칸, 칸의 자료형은 `From_dict` 가 실패로
- node 마다 `style` -> `link` -> `action` -> `items` 차례 - 적은 차례와 상관없음
- `args` 는 생성자 인자. 자식을 받는 클래스의 단순 인자(`vertical` 등)는 adapter 가 빼서 처리
- `place` 는 부모가 놓을 때 읽음 - 키는 부모의 adapter 가 정함. root, link 는 비어야 함
- `title` 은 부모의 adapter 가 읽음. 창(root, popup)은 창 제목. 없으면 key

짓는 차례
- 선언(`Node`) -> 부모를 주며 생성 -> 자식을 채움 -> 부모의 adapter 로 넣기
- 자식을 받는 클래스(adapter 가 있는 것)만 container. `items`, `link`, `action` 은 container 만
- root 의 `object_type` 은 채울 위젯의 틀, 본문 배치는 `layout`. root `items` 바로 아래는 container 만. popup 은 component 를
  바로 둬도 됨
- builder 는 파일을 모름 - 나눠 쓰기는 `Config_Space` 의 `file@`

key
- `objectName`, style selector, 묶음의 이름. `_` 로 시작 안 함
- container 마다 묶음 셋 - `.items`, `.link`, `.action`. 따로라 같은 key 여도 됨, Qt 이름과 안 부딪힘

영역
- `regions()` 가 있는 component 는 낼 영역 이름을 알림 - 보이는 link key 또는 그 page(root, popup)의 items key 여야 함.
  아니면 실패. link 는 적은 node 아래에서만 보임

link
- 늘 창 - `object_type` 은 틀(`QDialog` 하위), `args` 는 틀의 것. `layout` 이 있으면 틀의 `body` 에 걺
- Qt 부모는 link 를 적은 node - 창 꼴은 지킴, 부모 배치에 안 듦

action
- 첫 단은 붙는 자리 - `menu`(메뉴 막대), `context`(우클릭 메뉴)
- 그 아래는 `items` 가 있으면 하위 메뉴, 없으면 action(`title`, `args`). 한 node 의 action key 는 자리, 하위 메뉴와 상관없이 하나.
  두 자리에 붙이려면 두 번 적음

style
- 위에서 받은 것 위에 node 의 것을 덮어 아래로 넘김. 시트는 창과 제 `style` 이 있는 node 에만
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMainWindow, QWidget

from ..component.layout._adapter import Adapter
from ..style._sheet import Cascade, Key_names, Sheet
from ._make import Adapter_of, Find, Find_at, Install, Is_class, Make, Make_menu, Make_window
from ._names import Check_regions, Names
from ._node import ROOT, Action, Check_node, Node
from ._place import Bar, Put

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
    """한 번 짓는 동안의 상태 - 시트를 걸 자리, 모든 node key, 영역 이름 검사."""

    def __init__(self) -> None:
        self.sheets: list[tuple[QWidget, dict]] = []
        self.keys: set[str] = set()
        self.checks: list[tuple[str, set[str], frozenset[str], set[str]]] = []

    def fill(
        self, widget: QWidget, holder: QWidget, adapter: type[Adapter], node: Node, style: dict, where: str,
        window: bool, title: str | None, links: frozenset[str], page_keys: set[str],
    ) -> None:
        """container 하나를 채움 - `style` -> `link` -> `action` -> `items`.

        Args:
            widget: 묶음, style, 창 제목이 붙는 위젯.
            holder: 자식을 받는 위젯 - 보통 `widget`, root 와 popup 본문에서는 그 안의 것일 수 있음.
            adapter: `holder` 의 adapter.
            links: 위 node 들의 link key - 이 node 아래에서 영역 이름으로 보임.
            page_keys: 이 page(root 또는 popup)의 items key - 다 지은 뒤 영역 이름 검사에 씀.
        """
        _style = Cascade(style, node.style, where) if node.style else style
        if window or node.style:
            self.sheets.append((widget, _style))
        _title = node.title if node.title is not None else title
        if window and _title:
            widget.setWindowTitle(_title)
        for _attr in ("items", "link", "action"):
            _attach(widget, _attr, Names(), where)

        _links = links | frozenset(node.link)
        for _key_, _sub in node.link.items():
            self.link(widget, _key_, _sub, _style, f"{where}.link", _links)
        for _at, _tree in node.action.items():
            self.action(widget, holder, adapter, _at, _tree, f"{where}.action")
        for _key_, _sub in node.items.items():
            self.item(widget, holder, adapter, _key_, _sub, _style, f"{where}.items", _links, page_keys)

    def item(
        self, owner: QWidget, holder: QWidget, adapter: type[Adapter], key: str, sub: Node, style: dict,
        where: str, links: frozenset[str], page_keys: set[str],
    ) -> None:
        """배치에 드는 node 하나 - 부모를 주며 생성, 채움, 부모의 adapter 로 넣기."""
        _where = f"{where}.{key}"
        _cls = Find_at(sub.object_type, _where)
        _own = Adapter_of(_cls)
        _child = Make(_cls, sub.args, _where, holder)
        owner.items.put(key, _child, _where)
        _child.setObjectName(key)
        self.keys.add(key)
        page_keys.add(key)
        if callable(getattr(_child, "regions", None)):
            self.checks.append((_where, set(_child.regions()), links, page_keys))
        if _own is not None:
            self.fill(
                _child, _child, _own, sub, style, _where, window=False, title=None, links=links, page_keys=page_keys,
            )
        else:
            _container_only(sub, _where)
            if sub.style:
                self.sheets.append((_child, Cascade(style, sub.style, _where)))
        Put(holder, adapter, _child, sub.title if sub.title is not None else key, sub.place, _where)

    def link(self, owner: QWidget, key: str, sub: Node, style: dict, where: str,
             links: frozenset[str]) -> None:
        """배치에 안 드는 node 하나 - 늘 popup."""
        _where = f"{where}.{key}"
        if sub.place:
            raise ValueError(f"{_where}.place: a link is not placed - remove place")
        _pop, _holder, _adapter = Make_window(
            Find_at(sub.object_type, _where), sub.args, sub.layout, _where)
        _pop.setParent(owner, _pop.windowFlags())          # 창 꼴을 지킴 - 부모 배치에 안 듦
        _pop.setObjectName(key)
        owner.link.put(key, _pop, _where)
        self.keys.add(key)
        if _adapter is not None:
            self.fill(_pop, _holder, _adapter, sub, style, _where, window=True, title=key, links=links, page_keys=set())
            return
        _container_only(sub, _where)
        _style = Cascade(style, sub.style, _where) if sub.style else style
        self.sheets.append((_pop, _style))
        _pop.setWindowTitle(sub.title if sub.title is not None else key)

    def action(
        self, owner: QWidget, holder: QWidget, adapter: type[Adapter], at: str, tree: dict[str, Action], where: str,
    ) -> None:
        """action 첫 단 하나 - 붙는 자리. 자리 이름은 `Check_node` 가 검사함."""
        if at == "menu":
            _host = Bar(holder, adapter, where.rsplit(".", 1)[0])
        else:
            owner.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
            _host = owner
        Make_menu(owner, _host, tree, f"{where}.{at}")

    def apply(self) -> None:
        """다 지은 뒤 - 영역 이름을 검사하고 시트를 걺. 모든 key 를 안 뒤라 둘 다 여기서.

        Raises:
            KeyError: `Check_regions` 와 같음. style selector 의 맨 이름이 node key 이면서 클래스 이름일 때.
        """
        Check_regions(self.checks)
        for _w, _style in self.sheets:
            for _name in sorted(Key_names(_style, self.keys)):
                if Is_class(_name):
                    raise KeyError(f"style selector {_name!r} is both a node key and a class name")
        for _w, _style in self.sheets:
            _w.setStyleSheet(Sheet(_style, self.keys))


def Fill(widget: QWidget, config: Node, style: dict | None = None) -> None:
    """root node 를 이미 지은 page 틀에 채움. 본문은 `QMainWindow` 면 central widget, `body` 가 있으면 그것, 아니면 위젯.

    묶음, 창 제목, style 은 위젯(창)에. root 의 `args` 는 안 씀 - 틀은 소비처가 지음.

    Args:
        widget: root 위젯 - 소비처 page.
        config: root node - `object_type` 은 `widget` 의 틀.
        style: 위에서 받는 style - 공통 style. 비면 없음.

    Raises:
        TypeError: `Node` 가 아닐 때, `widget` 이 `object_type` 의 틀이 아닐 때, 생성자가 인자를 안 받을 때.
        ValueError: `Check_node` 와 같음, root 의 `place`, `layout` 없이 `items` 나 `action`, root items 에 container 가 아닌 것.
        KeyError: 없는 이름, 겹치는 key, 없는 영역 이름일 때.
    """
    Check_node(config)
    _frame = Find_at(config.object_type, ROOT)
    if not isinstance(widget, _frame):
        raise TypeError(f"{ROOT}: object_type {config.object_type!r} - got a {type(widget).__name__}")
    if config.place:
        raise ValueError(f"{ROOT}.place: the root is not placed - remove place")
    for _k, _sub in config.items.items():
        _where = f"{ROOT}.items.{_k}"
        if Adapter_of(Find_at(_sub.object_type, _where)) is None:
            raise ValueError(f"{_where}: root items must be containers - got {_sub.object_type!r}")
    if isinstance(widget, QMainWindow):                     # 제 layout 이 있음 - central widget 에 채움
        _body = QWidget()
        widget.setCentralWidget(_body)
    else:
        _body = getattr(widget, "body", widget)
    if config.layout:
        _holder, _adapter = Install(_body, Find_at(config.layout, f"{ROOT}.layout"), {}, f"{ROOT}.layout")
    elif config.items or config.action:
        raise ValueError(f"{ROOT}: items, action need a layout")
    else:
        _holder, _adapter = _body, Adapter
    _job = _Build()
    _job.fill(
        widget, _holder, _adapter, config, dict(style or {}), ROOT, window=True, title=None, links=frozenset(),
        page_keys=set(),
    )
    _job.apply()
