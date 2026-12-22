import json
import os
import subprocess
import sys
from pathlib import Path

from tailgate_core.local_jobs import default_source, read_jobs, write_job
from tailgate_core.models import JobState

ROOT = Path(__file__).resolve().parent.parent


def test_running_then_done(tmp_path):
    write_job(tmp_path, "build-1", pid=os.getpid())
    (job,) = read_jobs(tmp_path)
    assert job.state is JobState.RUNNING and job.source == "local"
    write_job(tmp_path, "build-1", state="done")
    (job,) = read_jobs(tmp_path)
    assert job.state is JobState.DONE


def test_vanished_unstamped_is_incomplete_not_done(tmp_path):
    write_job(tmp_path, "gone-1", pid=2**22 + 12345)  # no such pid
    (job,) = read_jobs(tmp_path)
    assert job.state is JobState.INCOMPLETE


def test_bad_files_skipped(tmp_path):
    (tmp_path / "junk.json").write_text("not json")
    (tmp_path / "evil.json").write_text(json.dumps({"id": "../evil", "pid": 1}))
    write_job(tmp_path, "ok-1", pid=os.getpid(), progress="38 events")
    jobs = read_jobs(tmp_path)
    assert [j.name for j in jobs] == ["ok-1"] and jobs[0].progress == "38 events"


def test_default_source_lists_registered_job(tmp_path):
    jobs_dir = tmp_path / "local-jobs"
    write_job(jobs_dir, "build-1", pid=os.getpid())
    source = default_source(ROOT, tmp_path)
    jobs, problems = source.fetch()
    assert problems == [] and [j.name for j in jobs] == ["build-1"]
    assert jobs[0].state is JobState.RUNNING


def test_helper_script_round_trip(tmp_path):
    script = ROOT / "scripts" / "tailgate-local-jobs.py"
    base = [sys.executable, str(script), "--dir", str(tmp_path)]
    subprocess.run([*base, "add", "build-1", str(os.getpid())], check=True)
    out = subprocess.run(base, check=True, capture_output=True, text=True).stdout
    (line,) = [json.loads(x) for x in out.splitlines() if x.strip()]
    assert line["id"] == "build-1" and line["state"] == "running"
    subprocess.run([*base, "done", "build-1", "--failed"], check=True)
    out = subprocess.run(base, check=True, capture_output=True, text=True).stdout
    assert json.loads(out)["state"] == "failed"
