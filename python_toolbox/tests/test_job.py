"""Job - 이름, workspace, 작업 구성 칸으로 지어지고, `Run(**기능 설정)` 이 기능 설정을 남기고 비교한 뒤 Work 를 돌려 `{이름: (코드, hash, 내용)}` 를 돌려줌.

입력 파일 없음. workspace 는 케이스마다 빈 폴더(`tmp_path`), 기록은 pytest 의 `caplog` 와 job 이 쓴 파일.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import pytest

from python_toolbox.config import Base_Config
from python_toolbox.run.job import CONFIG_FILE, FAILED, OK, STOPPED, Job
from python_toolbox.run.log import LOG_DIR, Attach, Detach, Log_Config, Log_Output
from python_toolbox.run.unit import Hash_of


@dataclass
class _Model_Config(Base_Config):
    patch: int = 32


class _Quiet(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        self.log.info("working")
        (self.save_path / "patch.txt").write_text(str(kw_function_configs["model"].patch))


class _Per_config(_Quiet):
    """결과 저장 경로를 기능 설정 hash 로 - `save_root` 아래."""

    def _Make_save_path(self, **kw_function_configs: Base_Config) -> Path:
        _path = self.save_root / Hash_of(kw_function_configs)[:6]
        _path.mkdir(parents=True, exist_ok=True)
        return _path


class _Reports_error(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        self.log.getChild("loader").error("broken sample")


class _Raises(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        raise RuntimeError("boom")


class _Stops(Job):
    def Work(self, **kw_function_configs: Base_Config) -> None:
        self.stop()


def test_job_flow(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    _model = {"model": _Model_Config()}

    # step : build - workspace must be there, save_root is not made yet, process configs are not taken
    _job = _Quiet("quiet", tmp_path, save_root=str(tmp_path / "out" / "quiet"))
    assert not _job.save_root.exists() and _job.save_path is None, "build: no save path before Run"
    with pytest.raises(FileNotFoundError):
        _Quiet("quiet", tmp_path / "nowhere", save_root=str(tmp_path / "out"))
    with pytest.raises(ValueError):
        _Quiet("quiet", tmp_path)
        pytest.fail("build: empty save_root")
    with pytest.raises(ValueError):
        _Quiet("quiet", tmp_path, save_root=str(tmp_path / "out"), meta={"model": {}})
        pytest.fail("build: process configs given to the job")
    with pytest.raises(TypeError):
        _Quiet("quiet", tmp_path, save_root=str(tmp_path / "out"), epochs=3)
        pytest.fail("build: unknown field")

    # step : clean work - result keyed by name, code 0, process configs hash, summary record
    _out = _job.Run(**_model)
    assert _out == {"quiet": (OK, Hash_of(_model), "Done")}, "ok: name -> (0, process hash, Done)"
    assert _job.save_path == _job.save_root, "ok: save path is save_root by default, made at Run"
    assert (_job.save_root / "patch.txt").read_text() == "32", "ok: Work got the process configs"
    _summary = caplog.records[-1]
    assert _summary.name == "job.quiet" and _summary.code == OK and _summary.errors == 0, "ok: summary fields"
    assert any(_r.getMessage() == "work started" and _r.started for _r in caplog.records), "ok: start time recorded"

    # step : process configs kept in save_root - same again passes, different ones fail without Work
    assert (_job.save_root / CONFIG_FILE).is_file(), "keep: process configs left in save_root"
    assert _job.Run(**_model)["quiet"][0] == OK, "keep: same identity passes"
    _code, _, _ = _job.Run(model=_Model_Config(patch=64))["quiet"]
    assert _code == FAILED, "keep: different identity fails"
    assert (_job.save_root / "patch.txt").read_text() == "32", "keep: Work not run on a mismatch"
    assert any("differ" in str(_r.exc_info[1]) for _r in caplog.records if _r.exc_info), "keep: differing path logged"

    # step : a consumer places the save path by the process configs - each identity its own folder under save_root
    _per = _Per_config("per", tmp_path, save_root=str(tmp_path / "out" / "per"))
    assert _per.Run(**_model)["per"][0] == OK, "save path: first identity"
    _first = _per.save_path
    assert _per.Run(model=_Model_Config(patch=64))["per"][0] == OK, "save path: other identity, other folder"
    assert _per.save_path != _first and _first.parent == _per.save_path.parent == _per.save_root, \
        "save path: folders under save_root"
    assert (_per.save_path / "patch.txt").read_text() == "64", "save path: Work wrote into it"

    # step : an error record fails with the failed code - also from a child logger with its own declaration
    _out_dir = str(tmp_path / "out" / "other")
    assert _Reports_error("err", tmp_path, save_root=_out_dir).Run()["err"][0] == FAILED, "error record: failed code"
    Attach("job.err2.loader", Log_Config(output=[Log_Output(format="text", to="loader.log")]), tmp_path)
    assert _Reports_error("err2", tmp_path, save_root=_out_dir).Run()["err2"][0] == FAILED, \
        "error record: declared child counted"
    Detach("job.err2.loader")

    # step : an exception is logged, not raised, and fails
    assert _Raises("raise", tmp_path, save_root=_out_dir).Run()["raise"][0] == FAILED, "exception: failed code"
    assert any(_r.exc_info and _r.levelno == logging.ERROR for _r in caplog.records), "exception: logged with trace"

    # step : a stop request ends with the stopped code
    _code, _, _content = _Stops("stop", tmp_path, save_root=_out_dir).Run()["stop"]
    assert _code == STOPPED and _content == "Stopped", "stop: stopped code"

    # step : own declaration - records go to its own file under the workspace log dir, detached after the run
    _logged = {"output": [{"format": "json", "to": "quiet.jsonl"}]}
    _Quiet("own", tmp_path, save_root=str(tmp_path / "out" / "own"), log=_logged).Run(**_model)
    _lines = [json.loads(_l) for _l in (tmp_path / LOG_DIR / "quiet.jsonl").read_text().splitlines()]
    assert [_l["message"] for _l in _lines] == ["work started", "working", "work done"], "own log: every record"
