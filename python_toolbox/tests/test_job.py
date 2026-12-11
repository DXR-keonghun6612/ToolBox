"""flow - meta 트리로 job 을 지어 멤버로 쥐고, 키마다 state 를 채워 일하고 바뀐 field 를 씀. 하위 job 의 등록 차례와
결과로 부모 state 덮어쓰기, `READS` 로 부모 state 에서 입력 가져오기, 종료 상태(돌려준 `Result`, `Job_Error`, 예외), 잠금, 멈춤, 워커, CLI.

입력 `tests/resource/flow/`
- `meta.yaml` : `workspace: .`, `save_root: out`, `log`(`DEBUG`, JSON `events.jsonl`), `steps` 셋
  - `train` : `file@./train.yaml` - 등록한 job, 설정 `test_job`(`epochs: 3`), 기능 설정 `model`, 단순한 값 `tag`
  - `region` : 등록한 job - 선언한 하위 job `segment` 에 기능 설정 `model`
  - `group` : 등록 안 한 이름 - 하위 job(`coded`)만 도는 job
- `model.yaml` : `test_model` - `patch: 32`, `depth: 50`
job, state 는 `tests/support/_jobs.py` - 워커가 다시 import 함.

workspace 는 빈 폴더(`tmp_path`) - cwd 를 거기로 옮김. 저장 바탕은 `out/`, 키 state 는 `out/<경로>/<키>/`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from support._jobs import Custom_Code, Model_Config, Region_State, Segment

from python_toolbox.constant import Code, Result
from python_toolbox.flow import LOCK_FILE, Build, Main, Run, Run_Code
from python_toolbox.flow.job import Job
from python_toolbox.output.log import LOG_DIR, Detach
from python_toolbox.system import File_Lock

_RES = Path(__file__).parent / "resource" / "flow"
_OK = Result(Code.OK)


def _State(folder: Path) -> Region_State:
    _state = Region_State()
    _state.Load(folder)
    return _state


def test_job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    _file = str(_RES / "meta.yaml")
    _out = tmp_path / "out"

    # step : build - the tree as members in meta order, classes by declaration, by name, or plain
    _top = Build(_file, ["steps.train.meta.model.patch=64"])
    _steps = [_s.name for _s in _top.steps]
    assert _top.save_root == _out, "build: save root under the workspace"
    assert _steps == ["train", "region", "group"], "build: top steps in meta order"
    _region = _top.region
    assert type(_region.segment) is Segment, "build: declared step class"
    assert _region.segment.save_root == _out / "region" / "segment", "build: place by the tree path"
    assert _region.segment.log.name == "job.region.segment", "build: logger under the parent"
    assert type(_top.group) is Job, "build: plain group for a name not registered"
    assert _top.group.coded.name == "group/coded", "build: step under the group"
    _model = _top.train.functions["model"]
    assert type(_model) is Model_Config, "build: function config by config_type"
    assert _model.patch == 64, "build: function config overridden"

    # step : a leaf - its key folder, function configs and plain values reach Work
    assert Run(_top.train, ["k"]) == {"k": _OK}, "leaf: ok"
    assert (_out / "train" / "k" / "done.txt").read_text() == "3 64 v1", "leaf: values reached Work"

    # step : a step alone - takes the read field from the parent state, writes changed fields
    assert Run(_region.segment, ["P1"], parent=Region_State(mesh="abc")) == {"P1": _OK}, "step: ok"
    _saved = _State(_out / "region" / "segment" / "P1")
    assert (_saved.mesh, _saved.labels) == ("abc", [3, 32]), "step: taken field and result saved"

    # step : the parent - steps in registered order on the parent state, a done step's state overwrites the parent's
    Region_State(mesh="abcd").Save(_out / "region" / "P2")
    assert Run(_region, ["P2"]) == {"P2": _OK}, "parent: ok"
    assert _State(_out / "region" / "segment" / "P2").labels == [4, 32], "parent: step got the parent state"
    assert _State(_out / "region" / "P2").labels == [4, 32], "parent: step result written into the parent state"
    assert _State(_out / "region" / "P1").labels == [], "parent: a step run alone leaves the parent alone"

    # step : run the top - its steps in order for one key; own record under the top workspace
    assert Run(_top, ["all"]) == {"all": _OK}, "top: ok"
    _events = [json.loads(_l) for _l in (tmp_path / LOG_DIR / "events.jsonl").read_text().splitlines()]
    _own = [_e for _e in _events if _e["name"] == "job"]
    assert any(_e["message"] == "key ended" for _e in _own), "top: own record"
    assert (_out.parent / "train" / LOG_DIR).is_dir(), "top: a step with its own log declaration records in its place"

    # step : end states - returned Result, Job_Error from deep, any other error is FAILED, a step's is the parent's
    _coded = _top.group.coded
    _results = Run(_coded, ["ok", "bad", "warn", "boom"])
    assert _results["ok"] == _OK, "end: ok"
    assert _results["bad"] == Result(Custom_Code.CUSTOM, "custom failure"), "end: own code by Job_Error"
    assert _results["warn"] == Result(Custom_Code.CUSTOM, "returned failure"), "end: returned state"
    assert _results["boom"].code == Code.FAILED, "end: other error is FAILED"
    assert "ValueError: boom" in _results["boom"].reason, "end: error in the reason"
    assert Run(_top.group, ["bad"])["bad"].code == Custom_Code.CUSTOM, "end: a step failure is the parent's"

    # step : lock - the same (job, key) held elsewhere is LOCKED
    with File_Lock(_out / "group" / "coded" / "ok" / LOCK_FILE):
        assert Run(_coded, ["ok"])["ok"].code == Run_Code.LOCKED, "lock: held key"

    # step : stop - a requested stop skips the keys and reaches the steps, cleared after the run
    _top.group.stop()
    assert _coded.stopped, "stop: steps follow"
    assert Run(_top.group, ["ok"]) == {}, "stop: no key run"
    assert Run(_top.group, ["ok"])["ok"] == _OK, "stop: cleared"

    # step : default key - one key of time and config hash
    assert re.fullmatch(r"\d{8}_\d{6}_[0-9a-f]{8}", next(iter(Run(_coded)))), "keys: default key"

    # step : workers - keys split to worker processes rebuilt from the same meta, state written by each
    _results = Run(_region.segment, ["a", "b"], workers=2, parent=Region_State(mesh="xy"))
    assert _results == {"a": _OK, "b": _OK}, f"workers: ok {_results}"
    assert _State(_out / "region" / "segment" / "b").labels == [2, 32], "workers: same tree and function configs"

    # step : CLI - named top steps, exit code is the number of not-ok key results
    assert Main([_file, "train", "steps.train.meta.tag=cli"]) == 0, "cli: ok"
    with pytest.raises(ValueError):
        Main([])

    # step : broken - no source, empty or missing workspace, an unknown leaf name
    with pytest.raises(ValueError):
        Build()
    with pytest.raises(ValueError):
        Build(meta={"steps": {}})
    with pytest.raises(FileNotFoundError):
        Build(meta={"workspace": str(tmp_path / "nowhere")})
    with pytest.raises(KeyError):
        Build(_file, ["steps.ghost.epochs=1"])

    Detach("job")
