"""config node - 위젯이든 배치든 틀이든 같은 꼴 `Node`, 메뉴 `Action`. 둘 다 python_toolbox `Config`, 자식도 같은 꼴로 재귀.

Qt 를 모름. 칸의 자료형은 `From_dict` 가 봄 - 여기는 builder 규칙만(`Check_node`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from python_toolbox.config import Config

__all__ = ["PLACES", "ROOT", "Action", "Check_node", "Node"]

#: 실패 글자의 경로 맨 앞 - root node.
ROOT = "root"

#: action 의 첫 단 - 붙는 자리.
PLACES = ("menu", "context")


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
    """config node 하나 - 지을 것은 `object_type`(틀, 부품 등록 이름, `qt_` 접두의 Qt 클래스).

    Attributes:
        title: 부모의 배치가 읽는 글자, 창이면 창 제목. 없으면 None.
        layout: 틀 node(root, link)의 본문 배치 이름. 틀이 아니면 비어야 함.
        args: 지을 것의 생성자 인자. root 틀은 소비처가 지으므로 안 씀.
        place: 부모가 이 node 를 놓을 때 읽는 정보 - 키는 부모의 adapter 가 정함.
        items: 배치에 드는 자식 - key -> node.
        link: 이 node 가 쥐는 창 - key -> 틀 node.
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


def Check_node(node: Node, where: str = ROOT, window: bool = True) -> None:
    """지은 node 를 builder 규칙으로 검사. 자식도 재귀로.

    Args:
        node: 검사할 node.
        where: 실패 글자에 붙일 자리.
        window: 틀 node(root, link) 인가 - `layout` 은 틀 node 만.

    Raises:
        TypeError: node 가 `Node` 가 아닐 때.
        ValueError: `object_type` 이 빔, 틀이 아닌 node 의 `layout`, 잘못된 key, 모르는 action 자리.
    """
    if not isinstance(node, Node):
        raise TypeError(f"{where}: expected a Node config - got {type(node).__name__}")
    if not node.object_type:
        raise ValueError(f"{where}: no object_type")
    if node.layout and not window:
        raise ValueError(f"{where}.layout: only a window node (root, link) has a layout")
    for _k, _sub in node.items.items():
        _key(_k, f"{where}.items")
        Check_node(_sub, f"{where}.items.{_k}", window=False)
    for _k, _sub in node.link.items():
        _key(_k, f"{where}.link")
        Check_node(_sub, f"{where}.link.{_k}", window=True)
    for _at, _tree in node.action.items():
        if _at not in PLACES:
            raise ValueError(f"{where}.action: unknown place {_at!r} - known {list(PLACES)}")
        _menu(_tree, f"{where}.action.{_at}")
