"""job 트리 엮기 - meta 로 맨 위 job 을 짓고 `steps` 를 따라 하위 job 을 지어 멤버로 붙임. 실행은 모름.

맨 위 meta - `workspace`(cwd 기준), `save_root`(`workspace` 기준), `log`, 기능 설정 `meta`, 하위 job `steps`.
job 하나의 meta - 설정 field, 기능 설정 `meta`, 하위 job `steps`.
설정 클래스는 `config_type` 이 그 job 의 `CONFIG` 하위에서 고름.
job 클래스 - 선언한 하위 job 이면 그 클래스, 아니면 이름으로 `JOBS`.
`JOBS` 에 없고 `steps` 가 있으면 하위 job 만 도는 `Job`.
"""
from __future__ import annotations

import weakref
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ..config import Config, Config_Space
from .job import JOBS, Job

#: job meta 에서 설정이 아닌 key - 기능 설정, 하위 job.
_TREE_KEYS = ("meta", "steps")
#: `Build` 로 지은 맨 위 job -> 그 meta(펼친 꼴).
_BUILT: weakref.WeakKeyDictionary[Job, dict[str, Any]] = (
    weakref.WeakKeyDictionary())


def Build(
    meta_path: str | Path | None = None, overrides: Sequence[str] = (), *,
    meta: dict[str, Any] | None = None, meta_folder: str | Path | None = None,
) -> Job:
    """meta 로 맨 위 job 을 짓고 `steps` 트리를 따라 내려가며 하위 job 을 지어 멤버로 붙임.

    Args:
        meta_path: meta 파일. 안의 `file@` 는 그 파일의 폴더 기준.
        overrides: 공간의 `경로=값`.
        meta: meta dict - 바탕, 파일이 덮음. 안의 `file@` 는 `meta_folder` 기준.
        meta_folder: `meta` 의 `file@` 기준 폴더. 비면 cwd.

    Raises:
        ValueError: `meta_path`, `meta` 둘 다 없음, `workspace` 가 빔.
        FileNotFoundError: meta 파일, `workspace` 없음.
        KeyError, TypeError: job 짓기 그대로 - `JOBS`, `CONFIGS` 에 없는 이름, 설정 field.
    """
    if meta_path is None and meta is None:
        raise ValueError("needs meta_path or meta")
    _space = Config_Space(meta, meta_folder)
    if meta_path is not None:
        _space.Load(meta_path)
    _space.Override(list(overrides))
    _root = _space.Get()
    if not _root.get("workspace"):
        raise ValueError("workspace is empty")
    _workspace = Path(_root["workspace"]).resolve()
    _kwarg = {_k: _v for _k, _v in _root.items() if _k not in ("workspace", *_TREE_KEYS)}
    _kwarg["save_root"] = str(_workspace / _root.get("save_root", ""))
    _top = Job("", _workspace, **_kwarg)
    _Grow(_space, _top, "")
    _BUILT[_top] = _space.Get(raw=True)
    return _top


def Meta_of(top: Job) -> dict[str, Any] | None:
    """`Build` 로 지은 맨 위 job 의 meta(펼친 꼴) - 같은 트리를 다시 지을 때. 아니면 None."""
    return _BUILT.get(top)


def _Grow(space: Config_Space, job: Job, at: str) -> None:
    """`at` 의 job meta 로 기능 설정을 쥐어 줌. `steps` 가 있으면 하위 job 을 하나씩 지어 붙이고 그 job 으로 다시."""
    _prefix = f"{at}." if at else ""
    _meta = space.Get(at)
    _functions = _meta.get("meta") or {}
    job.functions = {_k: _Function(space, f"{_prefix}meta.{_k}") for _k in _functions}
    for _member, _step_meta in (_meta.get("steps") or {}).items():
        _declared = getattr(job, _member, None)
        if isinstance(_declared, Job):
            _kind = type(_declared)
        else:
            _kind = _Kind(_member, bool(_step_meta.get("steps")))
        _kwarg = {_k: _v for _k, _v in _step_meta.items() if _k not in _TREE_KEYS}
        _kwarg["save_root"] = job.config.save_root
        _path = f"{job.name}/{_member}" if job.name else _member
        _step = _kind(_path, job.config.workspace, **_kwarg)
        job.Add_step(_member, _step)
        _Grow(space, _step, f"{_prefix}steps.{_member}")


def _Kind(name: str, has_steps: bool) -> type[Job]:
    """meta 만으로 엮은 job 의 클래스 - `JOBS` 의 그 이름, 없고 하위 job 이 있으면 `Job`.

    Raises:
        KeyError: `JOBS` 에 없는 잎 job.
    """
    try:
        return JOBS.Get(name)
    except KeyError:
        if has_steps:
            return Job
        raise


def _Function(space: Config_Space, at: str) -> Any:
    """기능 설정 하나 - `config_type` 이 있는 dict 면 설정으로 지음, 아니면 참조만 푼 값 그대로."""
    _value = space.Get(at)
    if isinstance(_value, dict) and _value.get("config_type"):
        return space.Build(at, Config)
    return _value
