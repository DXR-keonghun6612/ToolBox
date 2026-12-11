"""config node - 위젯이든 배치든 같은 꼴 `Node`, 메뉴 `Action`. 둘 다 자식이 같은 꼴로 재귀. Qt 를 모름.

- 읽기는 `Read_node` 하나 - dict 를 검사해 `Node` 로. 그 뒤 쓰는 쪽은 dict 를 안 봄
- 모르는 칸은 실패, 칸마다 자료형 검사. `class` 는 늘 있어야 함
- `items` 가 yaml 경로면 읽을 때 풂 - 그 node 를 적은 파일의 폴더 기준. 풀린 파일 안의 경로는 그 파일의 폴더 기준
- key 는 속성 이름이 되는 글자 - `_` 로 시작 안 함
- 실패 글자의 자리(`root.items.a`)는 읽는 동안 들고 내려감 - node 에 안 둠
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

from python_toolbox.file import Make_dict_from
from python_toolbox.schema import Data_Schema

__all__ = ["ACTION_FIELDS", "Action", "FIELDS", "Node", "PLACES", "ROOT", "Read_node"]

#: 실패 글자의 경로 맨 앞 - root node.
ROOT = "root"

#: node 칸 - config 의 이름.
FIELDS = ("title", "class", "args", "place", "items", "link", "action", "style")

#: action 의 첫 단 - 붙는 자리.
PLACES = ("menu", "context")

#: action node 칸 - `items` 가 있으면 하위 메뉴.
ACTION_FIELDS = ("title", "args", "items")


@dataclass
class Action(Data_Schema):
    """메뉴 node 하나 - `items` 가 있으면 하위 메뉴, 없으면 action.

    Attributes:
        title: 보일 글자. 없으면 key.
        args: `QAction` 생성자 인자. 하위 메뉴는 비어 있음.
        items: 하위 메뉴의 node.
    """

    title: str | None = None
    args: dict = field(default_factory=dict)
    items: dict[str, Action] = field(default_factory=dict)


@dataclass
class Node(Data_Schema):
    """config node 하나 - 위젯이든 배치든 같은 꼴.

    Attributes:
        cls: 클래스 이름 - config 의 `class`.
        title: 부모의 배치가 읽는 글자, 창이면 창 제목. 없으면 None.
        args: `cls` 의 생성자 인자.
        place: 부모가 이 node 를 놓을 때 읽는 정보 - 키는 부모의 adapter 가 정함.
        items: 배치에 드는 자식 - key -> node.
        link: 배치에 안 드는 자식(popup) - key -> node.
        action: 붙는 자리 -> 메뉴 tree.
        style: selector -> 속성 맵.
    """

    __custom_keys__: ClassVar[dict[str, str]] = {"cls": "class"}

    cls: str
    title: str | None = None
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


def _map(value: Any, where: str) -> dict:
    """맵인가.

    Raises:
        TypeError: 아닐 때.
    """
    if not isinstance(value, dict):
        raise TypeError(f"{where}: expected a map - got {type(value).__name__}")
    return value


def _fields(value: dict, known: tuple[str, ...], where: str) -> None:
    """모르는 칸이 없나.

    Raises:
        ValueError: 있을 때.
    """
    _unknown = [_k for _k in value if _k not in known]
    if _unknown:
        raise ValueError(f"{where}: unknown fields {_unknown} - known {list(known)}")


def _items(value: dict | str, base: Path, where: str) -> tuple[dict, Path]:
    """`items` - 맵, 또는 맵을 담은 파일 경로. 그 아래의 기준 폴더도.

    Raises:
        ValueError: 파일을 못 읽을 때, 담긴 것이 맵이 아닐 때.
    """
    if isinstance(value, dict):
        return value, base
    _path = base / value
    _read = Make_dict_from(_path)
    if _read.code or not isinstance(_read.data, dict):
        raise ValueError(f"{where}.items: cannot read a map from {_path} {_read.reason}")
    return _read.data, _path.parent


def _action(value: Any, where: str) -> Action:
    """메뉴 node 하나.

    Raises:
        TypeError: 맵이 아닐 때, `args` 가 맵이 아닐 때.
        ValueError: 모르는 칸, 잘못된 key, 하위 메뉴에 `args` 가 있을 때.
    """
    _value = _map(value, where)
    _fields(_value, ACTION_FIELDS, where)
    if "title" in _value and not isinstance(_value["title"], str):
        raise TypeError(f"{where}.title: wrong type - got {type(_value['title']).__name__}")
    if "items" in _value:
        if "args" in _value:
            raise ValueError(f"{where}: a submenu takes no args")
        return Action(_value.get("title"), {}, _menu(_value["items"], f"{where}.items"))
    return Action(_value.get("title"), _map(_value.get("args", {}), f"{where}.args"))


def _menu(value: Any, where: str) -> dict[str, Action]:
    """메뉴 tree 하나 - key -> 메뉴 node."""
    _out = {}
    for _k, _sub in _map(value, where).items():
        _key(_k, where)
        _out[_k] = _action(_sub, f"{where}.{_k}")
    return _out


def Read_node(value: Any, base: Path, where: str = ROOT) -> Node:
    """dict -> `Node`. 자식도 재귀로.

    Args:
        value: config node.
        base: `items` 파일 경로의 기준 폴더.
        where: 실패 글자에 붙일 자리.

    Raises:
        TypeError: node 가 맵이 아닐 때, 칸의 자료형이 어긋날 때.
        ValueError: 모르는 칸, `class` 없음, 잘못된 key, 모르는 action 자리, `items` 파일을 못 읽을 때.
    """
    _value = _map(value, where)
    _fields(_value, FIELDS, where)
    for _f, _want in (
        ("title", str), ("class", str), ("args", dict), ("place", dict), ("link", dict), ("action", dict),
        ("style", dict), ("items", (dict, str)),
    ):
        if _f in _value and not isinstance(_value[_f], _want):
            raise TypeError(f"{where}.{_f}: wrong type - got {type(_value[_f]).__name__}")
    if "class" not in _value:
        raise ValueError(f"{where}: no class")

    _items_map, _items_base = _items(_value.get("items", {}), base, where)
    _children = {}
    for _k, _sub in _items_map.items():
        _key(_k, f"{where}.items")
        _children[_k] = Read_node(_sub, _items_base, f"{where}.items.{_k}")
    _links = {}
    for _k, _sub in _value.get("link", {}).items():
        _key(_k, f"{where}.link")
        _links[_k] = Read_node(_sub, base, f"{where}.link.{_k}")
    _actions = {}
    for _at, _tree in _value.get("action", {}).items():
        if _at not in PLACES:
            raise ValueError(f"{where}.action: unknown place {_at!r} - known {list(PLACES)}")
        _actions[_at] = _menu(_tree, f"{where}.action.{_at}")
    return Node(
        _value["class"], _value.get("title"), _value.get("args", {}), _value.get("place", {}), _children, _links,
        _actions, _value.get("style", {}),
    )
