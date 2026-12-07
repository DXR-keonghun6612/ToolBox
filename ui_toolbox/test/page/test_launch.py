"""root page 의 launcher - `launch` 가 `Run` 을 작업 스레드에서 돌리고, popup 이 넘어오는 기록(launcher logger, job stdout)을
로그 칸으로, `job ended` 수를 진행으로 보임. 멈춤 버튼은 `launcher.Stop`.

입력 `test/resource/launch/`
- `launcher.yaml` : `project_name: ui`, `workspace: .`, `save_path: out`, `meta.quick`, `meta.broken`(둘 다 `file@./job.yaml`)
- `job.yaml` : `config_type: ui_test_job`, 기록 출력 `json` -> `stdout` 하나. 덮어쓰기로 다른 job 에도 씀
job 은 `test/support/_launch_jobs.py` - job 프로세스가 다시 import 함. workspace 는 빈 폴더(`tmp_path`) - cwd 를 거기로 옮김.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import support._launch_jobs  # noqa: F401 - job 을 JOBS 에 등록
from PySide6.QtTest import QTest
from python_toolbox.run.launcher import LAUNCHER_LOGGER, Launcher
from python_toolbox.run.log import Detach

from ui_toolbox.page import Main, Progress_popup

_RES = Path(__file__).parents[1] / "resource" / "launch"
_FILE = str(_RES / "launcher.yaml")
#: 덮어쓰기로 job 하나를 meta 에 - `job.yaml` 그대로.
_JOB = f"file@{_RES / 'job.yaml'}"


def _wait(ready, ms: int = 30000) -> None:
    """`ready()` 가 참이 될 때까지 이벤트를 돌림. 시간 안에 안 서면 실패."""
    for _ in range(ms // 20):
        if ready():
            return
        QTest.qWait(20)
    raise AssertionError("wait: condition not met in time")


def test_main_launch_flow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _main = Main({"class": "qt_QVBoxLayout"})
    _pop = Progress_popup()

    # step : no launcher - nothing to run
    with pytest.raises(RuntimeError):
        _main.launch(_pop)

    # step : run - every line of the launcher and the jobs in the log, ended jobs as progress, summary at the end
    _main.launcher = Launcher(_FILE)
    _main.launch(_pop)
    with pytest.raises(RuntimeError):
        _main.launch(_pop)
    _wait(lambda: not _pop.running)
    _lines = _pop.log.toPlainText().splitlines()
    assert any("launcher - job ended" in _l for _l in _lines), "run: launcher lines"
    assert any("job.quick - quick work" in _l for _l in _lines), "run: job lines"
    assert any("job.broken - broken" in _l for _l in _lines), "run: every job's lines"
    assert (_pop.bar.value(), _pop.bar.maximum()) == (2, 2), "run: ended jobs over meta jobs"
    assert _pop.state.text().startswith("끝 - 실패") and "quick : Done" in _pop.state.text(), f"run: {_pop.state.text()}"

    # step : run by name - only the named job, progress over the named jobs
    _main.launch(_pop, names=["quick"])
    _wait(lambda: not _pop.running)
    assert (_pop.bar.value(), _pop.bar.maximum()) == (1, 1), "names: progress over the named jobs"
    assert "job.broken" not in _pop.log.toPlainText() and _pop.state.text().startswith("끝 - 성공"), "names: only the named job"
    assert _pop.state.text().endswith("Done"), f"names: one job's content as is {_pop.state.text()}"

    # step : job args - passed to the launcher as is, a wrong name fails before launch
    _main.launcher = Launcher(_FILE, [f"keyed={_JOB}"])
    _main.launch(_pop, names=["keyed"], job_args={"keyed": {"keys": ["k1"]}})
    _wait(lambda: not _pop.running)
    assert "job.keyed - keyed work k1" in _pop.log.toPlainText() and _pop.state.text().startswith("끝 - 성공"), \
        f"job args: keys reached the job {_pop.state.text()}"
    _main.launch(_pop, names=["keyed"], job_args={"keyed": {"key": ["k1"]}})
    _wait(lambda: not _pop.running)
    assert _pop.state.text().startswith("끝 - 실패") and "ValueError" in _pop.state.text(), \
        f"job args: wrong name fails before launch {_pop.state.text()}"

    # step : stop - the button asks the launcher, the waiting job ends by its own work with the stop code
    _main.launcher = Launcher(_FILE, [f"wait={_JOB}"])
    _main.launch(_pop, names=["wait"])
    _wait(lambda: "job.wait - work started" in _pop.log.toPlainText())
    _pop._stop.click()
    _wait(lambda: not _pop.running)
    _lines = _pop.log.toPlainText().splitlines()
    assert any("job stop requested" in _l for _l in _lines), "stop: request recorded"
    assert any("job.wait - work failed" in _l for _l in _lines), "stop: waiting job ended early"
    assert _pop.state.text().startswith("끝 - 실패"), f"stop: stopped job is not ok {_pop.state.text()}"

    # step : a run that fails before launch - the reason in the log, ended as failed
    _main.launcher = Launcher(_FILE, [f"ghost={_JOB}"])
    _main.launch(_pop)
    _wait(lambda: not _pop.running)
    assert _pop.state.text().startswith("끝 - 실패 1") and "KeyError" in _pop.state.text(), "not launched: reason"
    assert _pop.log.toPlainText().count("job launched") == 0, "not launched: nothing launched"
    _pop.close()
    _main.close()

    Detach(LAUNCHER_LOGGER)
