#!/usr/bin/env python3
"""Bundled local job source for tailgate — also the register/finish helper.

    tailgate-local-jobs.py [--dir DIR]              list jobs (the source command)
    tailgate-local-jobs.py [--dir DIR] add NAME PID register a running job
    tailgate-local-jobs.py [--dir DIR] done NAME [--failed]
    tailgate-local-jobs.py [--dir DIR] note NAME --progress TEXT --last TEXT

DIR defaults to $TAILGATE_LOCAL_JOBS_DIR or ~/.hermes/plugin-data/tailgate/local-jobs.
Listing prints one JSON object per job and exits 0, per the source contract.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tailgate_core.local_jobs import read_jobs, write_job  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", default=os.environ.get("TAILGATE_LOCAL_JOBS_DIR")
                    or str(Path.home() / ".hermes" / "plugin-data" / "tailgate" / "local-jobs"))
    sub = ap.add_subparsers(dest="op")
    a = sub.add_parser("add")
    a.add_argument("name")
    a.add_argument("pid", type=int)
    d = sub.add_parser("done")
    d.add_argument("name")
    d.add_argument("--failed", action="store_true")
    n = sub.add_parser("note")
    n.add_argument("name")
    n.add_argument("--progress", default="")
    n.add_argument("--last", default="")
    args = ap.parse_args()
    jobs_dir = Path(args.dir)
    if args.op == "add":
        write_job(jobs_dir, args.name, pid=args.pid)
    elif args.op == "done":
        write_job(jobs_dir, args.name, state="failed" if args.failed else "done")
    elif args.op == "note":
        write_job(jobs_dir, args.name, progress=args.progress, last=args.last)
    else:
        for job in read_jobs(jobs_dir):
            print(json.dumps({"id": job.name, "state": str(job.state),
                              "elapsed_s": job.elapsed_s, "progress": job.progress,
                              "last": job.last}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
