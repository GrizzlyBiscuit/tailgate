"""Bundled local job source: tailgate works out of the box, no config needed.

A job is one small JSON file per handed-off process in a jobs directory:

    {"id": "build-1", "pid": 12345, "started": 1766400000,
     "progress": "38 events", "last": "bundle exec rspec"}

`scripts/tailgate-local-jobs.py add NAME PID` writes that file when a job
starts; `done NAME [--failed]` stamps its final state. Listing the jobs
(the source command tailgate runs each round) reports a job as running
while its exact pid is alive, and as its stamped final state afterwards.
A pid that vanished without a stamp is `incomplete`, never guessed done.

This is the default source when the user configured none, so a fresh
install reports real jobs instead of silently reporting nothing. Any
configured source replaces it entirely.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .models import NAME, Job, JobState

SOURCE_NAME = "local"


def default_source(plugin_root: Path, data_dir: Path):
    """The bundled source, as a Source, for when none is configured."""
    from .sources import Source

    script = plugin_root / "scripts" / "tailgate-local-jobs.py"
    return Source(SOURCE_NAME, ("python3", str(script), "--dir", str(data_dir / "local-jobs")))


def _pid_alive(pid: object) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists, owned by someone else
    return True


def read_jobs(jobs_dir: Path, now: float | None = None) -> list[Job]:
    """Every job file in the directory, as Jobs. Bad files are skipped."""
    now = time.time() if now is None else now
    jobs: list[Job] = []
    if not jobs_dir.is_dir():
        return jobs
    for path in sorted(jobs_dir.glob("*.json")):
        try:
            raw = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(raw, dict):
            continue
        name = raw.get("id")
        if not isinstance(name, str) or not NAME.match(name):
            continue
        started = raw.get("started")
        elapsed = int(now - started) if isinstance(started, (int, float)) and started <= now else None
        stamped = raw.get("state")
        if stamped in (JobState.DONE, JobState.FAILED, JobState.INCOMPLETE):
            state = JobState(stamped)
        elif _pid_alive(raw.get("pid")):
            state = JobState.RUNNING
        elif "pid" in raw:
            state = JobState.INCOMPLETE  # vanished unstamped: say so, don't guess
        else:
            state = JobState.QUEUED
        progress = raw.get("progress") if isinstance(raw.get("progress"), str) else ""
        last = raw.get("last") if isinstance(raw.get("last"), str) else ""
        jobs.append(Job(name, state, SOURCE_NAME, elapsed, progress, last))
    return jobs


def write_job(jobs_dir: Path, name: str, pid: int | None = None,
              state: str | None = None, progress: str = "", last: str = "") -> Path:
    """Create or update one job file. Returns its path."""
    if not NAME.match(name):
        raise ValueError(f"invalid job id {name!r}: use [a-z0-9][a-z0-9._-]{{0,62}}")
    jobs_dir.mkdir(parents=True, exist_ok=True)
    path = jobs_dir / f"{name}.json"
    raw: dict = {}
    if path.exists():
        try:
            raw = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            raw = {}
    raw["id"] = name
    raw.setdefault("started", int(time.time()))
    if pid is not None:
        raw["pid"] = pid
    if state is not None:
        raw["state"] = state
    if progress:
        raw["progress"] = progress
    if last:
        raw["last"] = last
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(raw, indent=1))
    tmp.replace(path)
    return path
