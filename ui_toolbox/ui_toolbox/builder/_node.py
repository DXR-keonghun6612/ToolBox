"""config node - root 든 위젯이든 배치든 link 든 같은 꼴 `Node`, 메뉴 `Action`. 둘 다 python_toolbox `Config`, 자식도
같은 꼴로 재귀.

Qt 를 모름. 칸의 자료형은 `From_dict` 가 봄 - 여기는 builder 규칙만(`Check_node`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from python_toolbox.config import Config

__all__ = ["LINK_EMPTY", "PLACES", "ROOT", "Action", "Check_node", "Node"]

#: 실패 글자의 경로 맨 앞 - root node.
ROOT = "root"

#: action 의 첫 단 - 붙는 자리.
PLACES = ("menu", "context")

#: link node 에서 비어야 하는 칸 - 속은 그 page 의 것.
LINK_EMPTY = ("layout", "place", "items", "link", "action", "style")


@dataclass
class Action(Config):
    """메뉴 node 하나 - `items` 가 있으면 하위 메뉴, 없으면 action.

    Attributes:
        title: 보일 글자. 없으면 key.
        args: `QAction` 생성자 인자. 하위 메뉴는 비어 있어야 함.
        items: 하위 메뉴의 node.
    """

    title: str | None = None
    args: dict = field(default_factory=dict)
    items: dict[str, Action] = field(default_factory=dict)


@dataclass
class Node(Config):
    """config node 하나 - 지을 것은 `object_type`(component 등록 이름, `qt_` 접두의 Qt 클래스, link 는 page 등록 이름).

    Attributes:
        title: 부모의 adapter 가 읽는 글자 - 없으면 key. root 는 창 제목, link 는 page 의 창 제목을 덮음.
        layout: root 의 본문 배치 이름. root 가 아니면 비어야 함.
        args: 지을 것의 생성자 인자. root 는 소비처가 지으므로 안 씀.
        place: 부모가 이 node 를 놓을 때 읽는 정보 - 키는 부모의 adapter 가 정함.
        items: 배치에 드는 자식 - key -> node. key 는 `objectName`, style selector, 묶음의 이름.
        link: 이 node 가 쥐는 popup page - key -> link node.
        action: 붙는 자리(`menu` 메뉴 막대, `context` 우클릭 메뉴) -> 메뉴 tree.
        style: selector -> 속성 맵.
    """

    title: str | None = None
    layout: str = ""
    args: dict = field(default_factory=dict)
    place: dict = field(default_factory=dict)
    items: dict[str, Node] = field(default_factory=dict)
    link: dict[str, Node] = field(default_factory=dict)
    action: dict[str, dict[str, Action]] = field(default_factory=dict)
    style: dict = field(default_factory=dict)


def _key(key: Any, where: str) -> None:
    """key 는 속성 이름이 되는 글자 - `_` 로 시작 안 함.

    Raises:
        ValueError: 아닐 때.
    """
    if not isinstance(key, str) or not key.isidentifier() or key.startswith("_"):
        raise ValueError(f"{where}: key must be an identifier not starting with '_' - got {key!r}")


def _menu(tree: dict[str, Action], where: str) -> None:
    """메뉴 tree 하나 - key, 하위 메뉴에 `args` 없음.

    Raises:
        ValueError: 잘못된 key, 하위 메뉴에 `args` 가 있을 때.
    """
    for _k, _sub in tree.items():
        _key(_k, where)
        if _sub.items:
            if _sub.args:
                raise ValueError(f"{where}.{_k}: a submenu takes no args")
            _menu(_sub.items, f"{where}.{_k}.items")


def _is_node(node: Any, where: str) -> None:
    """`Node` 인가.

    Raises:
        TypeError: 아닐 때.
    """
    if not isinstance(node, Node):
        raise TypeError(f"{where}: expected a Node config - got {type(node).__name__}")


def _children(node: Node, where: str) -> None:
    """node 의 `items`, `link`, `action` 을 검사.

    Raises:
        TypeError, ValueError: `_item`, `_link`, `_menu` 와 같음, 모르는 action 자리.
    """
    for _k, _sub in node.items.items():
        _key(_k, f"{where}.items")
        _item(_sub, f"{where}.items.{_k}")
    for _k, _sub in node.link.items():
        _key(_k, f"{where}.link")
        _link(_sub, f"{where}.link.{_k}")
    for _at, _tree in node.action.items():
        if _at not in PLACES:
            raise ValueError(f"{where}.action: unknown place {_at!r} - known {list(PLACES)}")
        _menu(_tree, f"{where}.action.{_at}")


def _item(node: Node, where: str) -> None:
    """배치에 드는 node 하나 - `object_type` 있음, `layout` 없음. 자식도 재귀로.

    Raises:
        TypeError: `Node` 가 아닐 때.
        ValueError: `object_type` 이 빔, `layout` 이 있음, 자식의 실패.
    """
    _is_node(node, where)
    if not node.object_type:
        raise ValueError(f"{where}: no object_type")
    if node.layout:
        raise ValueError(f"{where}.layout: only the root has a layout")
    _children(node, where)


def _link(node: Node, where: str) -> None:
    """link node 하나 - `object_type`, `title`, `args` 만.

    Raises:
        TypeError: `Node` 가 아닐 때.
        ValueError: `object_type` 이 빔, `LINK_EMPTY` 의 칸이 있음.
    """
    _is_node(node, where)
    if not node.object_type:
        raise ValueError(f"{where}: no object_type")
    _set = [_f for _f in LINK_EMPTY if getattr(node, _f)]
    if _set:
        raise ValueError(f"{where}: a link takes object_type, title, args only - remove {_set}")


def Check_node(node: Node) -> None:
    """root node 를 builder 규칙으로 검사. 자식, link 도 재귀로.

    Raises:
        TypeError: node 가 `Node` 가 아닐 때.
        ValueError: root 의 `object_type`, `place`, 자식의 빈 `object_type`, root 밖의 `layout`, link 의 `LINK_EMPTY` 칸,
            잘못된 key, 모르는 action 자리.
    """
    _is_node(node, ROOT)
    if node.object_type:
        raise ValueError(f"{ROOT}: the root takes no object_type - the page class is the frame")
    if node.place:
        raise ValueError(f"{ROOT}.place: the root is not placed - remove place")
    _children(node, ROOT)
