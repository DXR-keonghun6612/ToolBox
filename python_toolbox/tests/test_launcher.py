"""Launcher - launcher 설정으로 자기 설정과 meta 공간을 만들고, `Run` 때 job 마다 작업 구성 설정, 기능 설정을 지어 자기 프로세스로 띄우고
job 인자와 함께 돌려, 결과를 자기 기록에 남김. launcher 를 따라 끝나는 것은 `test_process`.

입력 `tests/resource/launcher/`
- `launcher.yaml` : `project_name`, `workspace: .`, `save_path: out`, `log`(`DEBUG`, JSON 출력 `events.jsonl` 하나),
  `meta.train`(`file@./train.yaml`), `meta.fail`(`config_type` 만)
- `train.yaml` : 경로 칸 없음, 기능 설정 `meta.model`(`file@./model.yaml`), `meta.loop`(`test_loop`, `max_iters`)
- `model.yaml` : `test_model` - `patch`, `depth`
- `big.yaml` : 다른 `patch` 의 `test_model` - argv `file@` 로 `train.meta.model` 을 바꿈
job 클래스와 기능 설정은 `tests/support/_jobs.py` - job 프로세스가 다시 import 함.

workspace 는 케이스마다 빈 폴더(`tmp_path`) - cwd 를 거기로 옮기고 설정은 `.` 기준 상대 경로.
job 은 기본 바탕 `out/` - 자리, 저장 위치 모두 `out/<job>/`, 기록은 그 아래 `.log/`.
"""
from __future__ import annotations

import json
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pytest
from support._jobs import Loop_Config, Model_Config

from python_toolbox.config import Base_Config
from python_toolbox.constant import Code
from python_toolbox.run.job import Run_Code
from python_toolbox.run.launcher import LAUNCHER_LOGGER, Launcher, Launcher_Config
from python_toolbox.log import LOG_DIR, Detach

_RES = Path(__file__).parent / "resource" / "launcher"


@dataclass
class _Det_Config(Launcher_Config):
    note: str = ""


class _Det_Launcher(Launcher):
    config: _Det_Config


def _Events(workspace: Path) -> list[dict]:
    return [json.loads(_l) for _l in (workspace / LOG_DIR / "events.jsonl").read_text().splitlines()]


def _Wait_until(ready, seconds: float = 30.0) -> None:
    """`ready()` 가 참이 될 때까지 기다림. 시간 안에 안 서면 실패."""
    _until = time.monotonic() + seconds
    while not ready():
        if time.monotonic() > _until:
            raise AssertionError("wait: condition not met in time")
        time.sleep(0.05)


def test_launcher_flow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _file = str(_RES / "launcher.yaml")

    # step : build - own config by the declared class, workspace checked, meta from its file, overrides on meta
    _launcher = _Det_Launcher(_file, ["train.meta.model.patch=64"])
    assert type(_launcher.config) is _Det_Config and _launcher.config.log.level == "DEBUG", \
        "build: declared config class, nested config built"
    assert type(_launcher.config.log.output[0]).__name__ == "Log_Output", "build: list of configs built"
    assert _launcher.space.Get("train.meta.loop.max_iters") == 100, "build: meta file@ relative to the launcher file"
    assert _launcher.space.Get("train.meta.model.patch") == 64, "build: override on meta"
    assert (tmp_path / LOG_DIR).is_dir(), "build: log dir made under the launcher workspace"
    with pytest.raises(ValueError):
        _Det_Launcher(_file, ["train.save_root"])
    with pytest.raises(FileNotFoundError):
        _Det_Launcher(str(_RES / "missing.yaml"))
    with pytest.raises(FileNotFoundError):
        _Det_Launcher(meta={"workspace": str(tmp_path / "nowhere")})
        pytest.fail("build: launcher workspace not there")
    with pytest.raises(ValueError):
        _Det_Launcher(meta={"meta": {}})
        pytest.fail("build: launcher workspace empty")

    # step : build from a dict - meta file@ relative to the given folder; with a file, the file overrides the dict
    _from_dict = _Det_Launcher(meta={"workspace": ".", "project_name": "dict", "meta": {"train": "file@./train.yaml"}},
                               meta_folder=_RES)
    assert _from_dict.config.project_name == "dict", "dict: own config from the dict"
    assert _from_dict.space.Get("train.meta.loop.max_iters") == 100, "dict: file@ relative to the given folder"
    _both = _Det_Launcher(_file, meta={"note": "kept", "project_name": "dict", "meta": {"extra": {"config_type": "test_job"}}},
                          meta_folder=tmp_path)
    assert (_both.config.note, _both.config.project_name) == ("kept", "det"), "both: dict base, file overrides"
    assert set(_both.space.Get()) == {"extra", "train", "fail"}, "both: job metas from both"
    with pytest.raises(ValueError):
        _Det_Launcher()
        pytest.fail("build: neither file nor dict")
    with pytest.raises(TypeError):
        _Det_Launcher(meta=["not", "a", "mapping"])
        pytest.fail("build: meta not a mapping")

    # step : run - each job in its own process, results by name, function configs by config_type, output in save_root
    _results = _launcher.Run()
    assert type(_launcher.space.Build("train.meta.model", Base_Config)) is Model_Config and \
        type(_launcher.space.Build("train.meta.loop", Base_Config)) is Loop_Config, "run: function configs by config_type"
    assert _results["train"] == (0, "Done"), "run: ok job -> (0, Done)"
    assert _results["fail"][0] == Code.FAILED, "run: failing job -> failed code"
    assert (tmp_path / "out" / "train" / "done.txt").read_text() == "3 64 ", \
        "run: job config by config_type, wrote into its save_root"

    # step : records - launcher: launched and ended per job only, under its workspace; jobs: their own, under the job place
    _events = _Events(tmp_path)
    assert {_e["name"] for _e in _events} == {LAUNCHER_LOGGER}, "record: no job detail in the launcher record"
    assert sorted((_e["message"], _e["job"]) for _e in _events) == \
        [("job ended", "fail"), ("job ended", "train"), ("job launched", "fail"), ("job launched", "train")], \
        "record: launched and ended per job"
    assert {_e["name"] for _e in _Events(tmp_path / "out" / "train")} == {"job.train"}, "record: job record in its place"

    # step : a meta change after build reaches the next run; a plain value goes to Work as is; names pick the jobs
    _launcher.space.Override(["train.meta.model.patch=7", "train.meta.tag=plain"])
    _named = _launcher.Run(["train"])
    assert set(_named) == {"train"} and _named["train"][0] == 0, "names: only the named job"
    assert (tmp_path / "out" / "train" / "done.txt").read_text() == "3 7 plain", \
        "change: built at run, plain value as is"
    with pytest.raises(KeyError):
        _launcher.Run(["nowhere"])

    # step : job bases - per job, the launcher workspace or the save base; the save location stays under the save base
    assert _launcher.Run(["train"], job_bases={"train": "workspace"})["train"][0] == 0, "bases: ok"
    assert (tmp_path / "train" / LOG_DIR).is_dir(), "bases: job place under the launcher workspace"
    assert (tmp_path / "out" / "train" / "done.txt").is_file(), "bases: save location under the save base"
    with pytest.raises(ValueError):
        _launcher.Run(["train"], job_bases={"train": "nowhere"})
        pytest.fail("bases: unknown base")
    with pytest.raises(KeyError):
        _launcher.Run(["train"], job_bases={"fail": "workspace"})
        pytest.fail("bases: for a job not run")

    # step : job args - named args of the job's Run, checked by its signature before any launch
    _keyed = _Det_Launcher(_file, ["keyed.config_type=test_job"])
    assert _keyed.Run(["keyed"], {"keyed": {"keys": ["a"], "workers": 1}})["keyed"][0] == 0, "job args: ok"
    assert (tmp_path / "out" / "keyed" / "a.txt").is_file() and not (tmp_path / "out" / "keyed" / "b.txt").exists(), \
        "job args: keys reached the job"
    _count = len(_Events(tmp_path))
    with pytest.raises(ValueError):
        _keyed.Run(["keyed"], {"keyed": {"worker": 2}})
        pytest.fail("job args: not a named arg of Run - would be swallowed as a function config")
    with pytest.raises(ValueError):
        _launcher.Run(["train"], {"train": {"keys": ["a"]}})
        pytest.fail("job args: plain Job.Run takes none")
    with pytest.raises(KeyError):
        _keyed.Run(["keyed"], {"train": {}})
        pytest.fail("job args: for a job not run")
    _keyed.space.Override(["keyed.meta.workers=2"])
    with pytest.raises(ValueError):
        _keyed.Run(["keyed"], {"keyed": {"workers": 2}})
        pytest.fail("job args: same name as a function config")
    assert len(_Events(tmp_path)) == _count, "job args: nothing launched on a bad name"

    # step : CLI - argv cut into the launcher file, overrides, job names; exit code is the number of not-ok jobs
    assert _Det_Launcher.Main([_file, "train", "train.meta.model.patch=5"]) == 0, "cli: named job ok"
    assert (tmp_path / "out" / "train" / "done.txt").read_text() == "3 5 ", "cli: override reached the job"
    assert _Det_Launcher.Main([_file, "fail"]) == 1, "cli: one failed"
    with pytest.raises(ValueError):
        _Det_Launcher.Main([])
    with pytest.raises(KeyError):   # `=` 를 빠뜨린 덮어쓰기는 job 이름으로 읽혀 meta 에 없다고 실패
        _Det_Launcher.Main([_file, "train.meta.loop.max_iters10"])

    # step : a broken job config, function config, job name or a path in the job meta stops the run before any launch
    _count = len(_Events(tmp_path))
    for _bad, _error in [(["train.meta.loop.max_iter=1"], TypeError), (["train.meta.loop.config_type=nowhere"], KeyError),
                         (["train.bogus=1"], TypeError), (["train.epochs=0"], ValueError),
                         (["train.config_type="], ValueError), (["train.config_type=test_loop"], TypeError),
                         (["ghost.config_type=test_job"], KeyError),
                         (["train.workspace=."], ValueError), (["train.save_root=elsewhere"], ValueError)]:
        _bad_launcher = _Det_Launcher(_file, _bad)
        with pytest.raises(_error):
            _bad_launcher.Run()
    assert len(_Events(tmp_path)) == _count, "broken: nothing launched, nothing recorded"

    # step : a job that cannot be built in its process - the reason as the result
    _code, _content = _Det_Launcher(_file, ["unbuilt.config_type=test_job"]).Run(["unbuilt"])["unbuilt"]
    assert _code == Code.FAILED and "FileNotFoundError" in _content, "build fail: reason in the result"

    # step : a job process that ends without a result - its own exit code, or killed by a signal
    _code, _content = _Det_Launcher(_file, ["crash.config_type=test_job"]).Run(["crash"])["crash"]
    assert _code == 5 and "without a result" in _content, "crash: exit code, no result"
    _code, _content = _Det_Launcher(_file, ["killed.config_type=test_job"]).Run(["killed"])["killed"]
    assert _code == Run_Code.KILLED and "signal 9" in _content, f"killed: killed code {_code} {_content}"

    # step : stop from another thread while Run blocks - the waiting job ends by its own Work with the stop code
    _waiting = _Det_Launcher(_file, ["wait.config_type=test_job"])
    _count = len(_Events(tmp_path))
    _out: dict = {}
    _runner = threading.Thread(target=lambda: _out.update(_waiting.Run()))
    _runner.start()
    _Wait_until(lambda: any(_e["message"] == "job launched" and _e["job"] == "wait"
                            for _e in _Events(tmp_path)[_count:]))
    _waiting.Stop()
    _runner.join(timeout=30)
    assert not _runner.is_alive(), "stop: Run returned"
    assert _out["wait"][0] == Run_Code.STOPPED and set(_out) == {"train", "fail", "wait"}, "stop: waiting job stopped, all results"
    _waiting.Stop()  # 도는 job 없음 - 할 일 없음

    # step : argv file@ swaps a process config relative to cwd
    shutil.copy(_RES / "big.yaml", tmp_path / "big.yaml")
    _swapped = _Det_Launcher(_file, ["train.meta.model=file@./big.yaml"])
    assert _swapped.Run(["train"])["train"][0] == 0, "override: job ran with the swapped file"
    assert (tmp_path / "out" / "train" / "done.txt").read_text() == "3 128 ", "override: swapped file reached the job"

    Detach(LAUNCHER_LOGGER)
