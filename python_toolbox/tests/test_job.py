"""Job - 이름, 바탕 경로, 작업 구성 칸(저장 바탕 포함)으로 지어지며 job 자리, 저장 위치를 정하고, `Run(**기능 설정)` 이 자리를 만들고
기록을 건 뒤 Work 를 돌려 `{이름: (코드, 내용)}` 를 돌려줌. 코드는 `Code`, 이어 붙인 enum 의 코드는 `Fail`, `Job_Error` 로 매김.

입력 파일 없음. 바탕 경로는 케이스마다 빈 폴더(`tmp_path`), 기록은 pytest 의 `caplog` 와 job 이 쓴 파일.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import Any

import pytest

from python_toolbox.config import Base_Config
from python_toolbox.constant import Code
from python_toolbox.run.job import Job, Job_Error, Run_Code
from python_toolbox.log import LOG_DIR, Attach, Detach, Log_Config, Log_Output


@dataclass
class _Model_Config(Base_Config):
    patch: int = 32


class _Quiet(Job):
    def Work(self, **kw_function_configs: Any) -> None:
        self.log.info("working")
        _text = f"{kw_function_configs['model'].patch} {kw_function_configs.get('tag', '')}"
        (self.save_root / "patch.txt").write_text(_text)


class _Reports_error(Job):
    def Work(self, **kw_function_configs: Any) -> None:
        self.log.getChild("loader").error("broken sample")


class _Raises(Job):
    def Work(self, **kw_function_configs: Any) -> None:
        raise RuntimeError("boom")


class _Own_code(IntEnum):
    LIGHT = max(Code) + 1
    HEAVY = max(Code) + 2


class _Coded(Job):
    """`Fail` 로 `LIGHT`, 이어 `HEAVY` 의 `Job_Error` - 큰 코드로 끝남."""

    def Work(self, **kw_function_configs: Any) -> None:
        self.Fail(_Own_code.LIGHT, "light point")
        raise Job_Error(_Own_code.HEAVY, "heavy point")


class _Stops(Job):
    def Work(self, **kw_function_configs: Any) -> None:
        self.stop()


class _Elsewhere(Job):
    """저장 위치를 `<바탕 경로>/shared` 로 - 이름 폴더 없음."""

    def Locate_save_root(self):
        return Path(self.config.workspace) / "shared"


def test_job_flow(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    _model = {"model": _Model_Config()}

    # step : build - base path must be there; job place <base>/<name>, save location <save_root>/<name>, cache under the
    #        job place - none made yet; function configs are not taken
    _save = str(tmp_path / "out")
    _job = _Quiet("quiet", tmp_path, save_root=_save)
    assert _job.workspace == tmp_path / "quiet", "build: job place under the base path"
    assert _job.save_root == tmp_path / "out" / "quiet", "build: save location under the save base"
    assert _job.cache_root == tmp_path / "quiet" / ".cache", "build: cache under the job place"
    assert not _job.workspace.exists() and not _job.save_root.exists(), "build: nothing made at build"
    with pytest.raises(FileNotFoundError):
        _Quiet("quiet", tmp_path / "nowhere", save_root=_save)
        pytest.fail("build: base path not there")
    with pytest.raises(ValueError):
        _Quiet("quiet", tmp_path)
        pytest.fail("build: empty save_root")
    with pytest.raises(ValueError):
        _Quiet("quiet", tmp_path, save_root=_save, meta={"model": {}})
        pytest.fail("build: function configs given to the job")
    with pytest.raises(TypeError):
        _Quiet("quiet", tmp_path, save_root=_save, epochs=3)
        pytest.fail("build: unknown field")

    # step : a job that needs another place overrides the location
    assert _Elsewhere("moved", tmp_path, save_root=_save).save_root == tmp_path / "shared", "override: own location"

    # step : clean work - result keyed by name, save_root made with a warning, configs and plain values reach Work
    _out = _job.Run(**_model, tag="first")
    assert _out == {"quiet": (Code.OK, "Done")}, "ok: name -> (0, Done)"
    assert (_job.save_root / "patch.txt").read_text() == "32 first", "ok: Work got a config and a plain value"
    assert any(_r.getMessage() == "save root made" and _r.levelno == logging.WARNING for _r in caplog.records), \
        "ok: made save_root warned"
    _summary = caplog.records[-1]
    assert _summary.name == "job.quiet" and _summary.code == Code.OK and _summary.errors == 0, "ok: summary fields"
    assert any(_r.getMessage() == "work started" and _r.started for _r in caplog.records), "ok: start time recorded"

    # step : an existing save_root - used as is, no warning
    caplog.clear()
    assert _job.Run(**_model)["quiet"][0] == Code.OK, "again: ok"
    assert not any(_r.getMessage() == "save root made" for _r in caplog.records), "again: no warning"

    # step : an error record fails with the failed code - also from a child logger with its own declaration
    _out_dir = _save
    assert _Reports_error("err", tmp_path, save_root=_out_dir).Run()["err"][0] == Code.FAILED, "error record: failed code"
    Attach("job.err2.loader", Log_Config(output=[Log_Output(format="text", to="loader.log")]), tmp_path)
    assert _Reports_error("err2", tmp_path, save_root=_out_dir).Run()["err2"][0] == Code.FAILED, \
        "error record: declared child counted"
    Detach("job.err2.loader")

    # step : an exception is logged, not raised, and fails
    assert _Raises("raise", tmp_path, save_root=_out_dir).Run()["raise"][0] == Code.FAILED, "exception: failed code"
    assert any(_r.exc_info and _r.levelno == logging.ERROR for _r in caplog.records), "exception: logged with trace"

    # step : codes set by fail and Job_Error - the larger one, its name as the content; cleared on the next run
    _coded = _Coded("coded", tmp_path, save_root=_out_dir)
    _code, _content = _coded.Run()["coded"]
    assert _code == _Own_code.HEAVY and _content == "HEAVY - 2 error records", f"coded: larger code {_code} {_content}"
    assert _coded.code == _Own_code.HEAVY, "coded: kept on the job"
    assert _job.Run(**_model)["quiet"] == (Code.OK, "Done") and _job.code == Code.OK, "coded: another job unaffected"

    # step : a stop request ends with the stopped code
    _code, _content = _Stops("stop", tmp_path, save_root=_out_dir).Run()["stop"]
    assert _code == Run_Code.STOPPED and _content == "STOPPED", "stop: stopped code"

    # step : own declaration - records go to its own file under the workspace log dir, detached after the run
    _logged = {"output": [{"format": "json", "to": "quiet.jsonl"}]}
    _Quiet("own", tmp_path, save_root=_save, log=_logged).Run(**_model)
    _lines = [json.loads(_l) for _l in (tmp_path / "own" / LOG_DIR / "quiet.jsonl").read_text().splitlines()]
    assert [_l["message"] for _l in _lines] == ["work started", "job workspace made", "save root made", "working",
                                                "work done"], "own log: every record, under the job place"
