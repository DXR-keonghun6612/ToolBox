"""node - yaml 을 `Config_Space` 로 읽어 `Node`(`Config`) 로 짓고 builder 규칙으로 검사하는 흐름. 재귀 자식, 나눠 쓴 파일,
link, action, 실패 갈래. 위젯을 안 지음.

입력 `tests/resource/builder/`
- `node.yaml` : root - args, style, link `pick`(page 이름, 제목, args), menu action, `list`(표), `detail`(`file@`)
- `detail.yaml` : `items` 맵 하나 - `note`(qt_QLabel), `doc`(Tree_View)
- `node_bad.yaml` : 실패 경우 - key 가 경우 이름, 값이 root node
- `missing_file.yaml` : 없는 파일을 `file@` 로 가리킴
"""

from __future__ import annotations

from pathlib import Path

import pytest
from python_toolbox.config import Config_Space

from ui_toolbox.builder._node import Action, Check_node, Node

_RESOURCE = Path(__file__).parents[1] / "resource" / "builder"


def _node(file: str, at: str = "") -> Node:
    """yaml 을 읽어(소비처와 같은 길) `Node` 로 짓고 검사."""
    _space = Config_Space()
    _space.Load(_RESOURCE / file)
    _built = Node.From_dict(_space.Get(at))
    Check_node(_built)
    return _built


#: `node_bad.yaml` 의 경우 -> 나야 할 실패.
_BAD = {
    "root_object_type": ValueError, "no_object_type": ValueError,
    "unknown_field": TypeError, "args_type": TypeError, "title_type": TypeError,
    "leading_underscore": ValueError, "layout_on_non_window": ValueError, "link_key": ValueError,
    "link_with_items": ValueError,
    "unknown_place": ValueError, "submenu_args": ValueError, "action_unknown_field": TypeError,
}


def test_node_flow():
    # step : 짓기 - root 칸
    _root = _node("node.yaml")
    assert isinstance(_root, Node), "build: root is a Node"
    assert (_root.object_type, _root.title, _root.args) == ("", "Records", {"handleWidth": 2}), \
        "build: root fields - no object_type"
    assert _root.style == {"QLabel": {"color": "red"}}, "build: style as written"

    # step : 자식 - 재귀로 Node, 안 적은 칸은 빈 값
    _table = _root.items["list"].items["table"]
    assert isinstance(_table, Node) and _table.object_type == "Table_View", "children: nested Node"
    assert (_table.items, _table.link, _table.action, _table.args) == ({}, {}, {}, {}), "children: unwritten is empty"
    assert _table.title is None and _table.layout == "", "children: unwritten title, layout"

    # step : 나눠 쓴 파일 - file@ 이 맵으로 풀림
    _detail = _root.items["detail"].items
    assert list(_detail) == ["note", "doc"], "file: map from detail.yaml"
    assert _detail["doc"].args == {"depth": 2}, "file: node args"
    with pytest.raises(FileNotFoundError):
        _node("missing_file.yaml")
        pytest.fail("file: missing file")

    # step : link - 자식과 같은 꼴, page 이름, 제목, args 만
    _pick = _root.link["pick"]
    assert isinstance(_pick, Node) and _pick.items == {} and _pick.layout == "", "link: Node without contents"
    assert (_pick.object_type, _pick.title, _pick.args) == ("Pick_Popup", "Pick", {"modal": True}), "link: fields"

    # step : action - 자리 -> 메뉴 tree
    _file = _root.action["menu"]["file"]
    assert isinstance(_file, Action) and _file.args == {}, "action: submenu"
    _open = _file.items["open"]
    assert (_open.title, _open.args) == ("Open", {"shortcut": "Ctrl+O"}), "action: leaf"

    # step : 실패 - node_bad.yaml 의 경우마다, Node 가 아닌 것
    for _case, _error in _BAD.items():
        with pytest.raises(_error):
            _node("node_bad.yaml", _case)
            pytest.fail(f"{_case}: expected {_error.__name__}")
    with pytest.raises(TypeError):
        Check_node({"object_type": "qt_QLabel"})
        pytest.fail("check: not a Node")
