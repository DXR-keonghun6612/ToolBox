"""앱 설정 - 파일이 없으면 기본값으로 짓고 씀, 있으면 읽어 지음, 못 읽는 파일은 실패.

파일은 케이스마다 빈 폴더(`tmp_path`).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from python_toolbox.config import Config
from python_toolbox.file import Read_from, Write_to

from ui_toolbox.app import Load_app_config


@dataclass
class _App_Config(Config):
    name: str = "app"
    project: dict = field(default_factory=dict)


def test_app_config_flow(tmp_path):
    _path = tmp_path / "config" / "app.yaml"

    # step : 없음 - 기본값으로 짓고 그 경로에 씀, 없는 폴더는 만듦
    _config = Load_app_config(_App_Config, _path)
    assert (_config.name, _config.project) == ("app", {}), "missing: defaults"
    _read = Read_from(_path)
    assert _read.code == 0 and _read.data == _config.Serialize(), "missing: written with the defaults"
    _meta = _read.data

    # step : 있음 - 읽어 지음
    Write_to(_path, {**_meta, "name": "edited", "project": {"a": {"canon": "/x"}}})
    _read = Load_app_config(_App_Config, _path)
    assert (_read.name, _read.project) == ("edited", {"a": {"canon": "/x"}}), "present: read from the file"
    Write_to(_path, {**_meta, "nope": 1})
    with pytest.raises(TypeError):
        Load_app_config(_App_Config, _path)
        pytest.fail("present: unknown field")
    _path.write_text("- not\n- a mapping\n", encoding="utf-8")
    with pytest.raises(ValueError):
        Load_app_config(_App_Config, _path)
        pytest.fail("present: not a mapping")
