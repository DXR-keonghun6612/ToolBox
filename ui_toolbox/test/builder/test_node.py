"""node - config dict 를 `Node` 로 읽는 흐름. 재귀 자식, items 파일, link, action, 실패 갈래. 위젯을 안 지음.

입력 `test/resource/builder/detail.yaml` : `items` 맵 하나 - `note`(qt_QLabel), `doc`(Tree_view, `open: {path: pick}`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ui_toolbox.builder._node import Action, Node, Read_node

_RESOURCE = Path(__file__).parents[1] / "resource" / "builder"

_CONFIG = {
    "title": "Records",
    "class": "qt_QSplitter",
    "args": {"handleWidth": 2},
    "style": {"QLabel": {"color": "red"}},
    "link": {
        "pick": {"class": "qt_QVBoxLayout", "items": {"columns": {"class": "Choices_check"}}},
    },
    "action": {
        "menu": {
            "file": {"items": {"open": {"title": "Open", "args": {"shortcut": "Ctrl+O"}}}},
        },
    },
    "items": {
        "list": {"class": "qt_QVBoxLayout", "items": {"table": {"class": "Table_view"}}},
        "detail": {"class": "qt_QVBoxLayout", "items": "detail.yaml"},
    },
}


def _bad(config: object, error: type, step: str) -> None:
    with pytest.raises(error):
        Read_node(config, _RESOURCE)
        pytest.fail(f"{step}: expected {error.__name__}")


def test_node_flow():
    # step : 읽기 - root 칸
    _root = Read_node(_CONFIG, _RESOURCE)
    assert isinstance(_root, Node), "read: root is a Node"
    assert (_root.cls, _root.title, _root.args) == ("qt_QSplitter", "Records", {"handleWidth": 2}), "read: root fields"
    assert _root.style == {"QLabel": {"color": "red"}}, "read: style as written"
    _bad([], TypeError, "read: node not a map")
    _bad({"items": {}}, ValueError, "read: no class")
    _bad({"class": "qt_QLabel", "size": 1}, ValueError, "read: unknown field")
    _bad({"class": "qt_QLabel", "args": [1]}, TypeError, "read: args type")
    _bad({"class": "qt_QLabel", "title": 1}, TypeError, "read: title type")

    # step : 자식 - 재귀로 Node, 안 적은 칸은 빈 맵
    _table = _root.items["list"].items["table"]
    assert isinstance(_table, Node) and _table.cls == "Table_view", "children: nested Node"
    assert (_table.items, _table.link, _table.action, _table.args) == ({}, {}, {}, {}), "children: unwritten is empty"
    assert _table.title is None, "children: unwritten title is None"
    _bad({"class": "qt_QVBoxLayout", "items": {"_x": {"class": "qt_QLabel"}}}, ValueError, "children: leading underscore")

    # step : items 파일 - 경로가 맵으로 풀림
    _detail = _root.items["detail"].items
    assert list(_detail) == ["note", "doc"], "items file: map from detail.yaml"
    assert _detail["doc"].args == {"depth": 2, "open": {"path": "pick"}}, "items file: node args"
    _bad({"class": "qt_QVBoxLayout", "items": "nothing.yaml"}, ValueError, "items file: missing file")

    # step : link - 자식과 같은 꼴
    _pick = _root.link["pick"]
    assert isinstance(_pick, Node) and list(_pick.items) == ["columns"], "link: Node with items"
    _bad({"class": "qt_QVBoxLayout", "link": {"a-b": {"class": "qt_QLabel"}}}, ValueError, "link: key not an identifier")

    # step : action - 자리 -> 메뉴 tree, 하위 메뉴는 args 없음
    _file = _root.action["menu"]["file"]
    assert isinstance(_file, Action) and _file.args == {}, "action: submenu"
    assert _file.items["open"] == Action("Open", {"shortcut": "Ctrl+O"}), "action: leaf"
    _bad({"class": "qt_QVBoxLayout", "action": {"tool": {}}}, ValueError, "action: unknown place")
    _bad(
        {"class": "qt_QVBoxLayout", "action": {"menu": {"a": {"args": {}, "items": {}}}}},
        ValueError,
        "action: submenu with args",
    )
    _bad({"class": "qt_QVBoxLayout", "action": {"menu": {"a": {"size": 1}}}}, ValueError, "action: unknown field")
