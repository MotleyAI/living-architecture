"""Item 7: one `checker-spike` workflow run as a report: each build job's wheel build times (clean runner), each wheel's
size and the size of the compiled file inside it, each smoke job's outcome; plus the local Linux builds when given.
Reads the run through `gh`. Prints one JSON report.

Usage: build_report.py RUN_ID [--local FILE] [--out FILE]   (FILE: the local builds' JSON, from local_build.py)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any


class Args(argparse.Namespace):
    run: str
    local: Path | None
    out: Path | None


def _gh(*args: str) -> Any:
    done = subprocess.run(["gh", *args], capture_output=True, text=True, check=True)
    return json.loads(done.stdout) if done.stdout.strip() else None


def _seconds(step: dict[str, Any]) -> float | None:
    if not step.get("started_at") or not step.get("completed_at"):
        return None
    start = datetime.fromisoformat(step["started_at"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(step["completed_at"].replace("Z", "+00:00"))
    return (end - start).total_seconds()


def jobs(run: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for job in _gh("api", f"repos/{{owner}}/{{repo}}/actions/runs/{run}/jobs?per_page=100", "--jq", ".jobs"):
        steps = {s["name"]: _seconds(s) for s in job["steps"]}
        found.append({"name": job["name"], "conclusion": job["conclusion"], "runner": job.get("labels"),
                      "seconds": _seconds(job), "steps": steps})
    return found


def wheels(run: str) -> list[dict[str, Any]]:
    """Every wheel the run uploaded: its size and the size of the compiled module or binary inside it."""
    out: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="build-report-") as where:
        subprocess.run(["gh", "run", "download", run, "--dir", where], check=True, capture_output=True)
        for wheel in sorted(Path(where).rglob("*.whl")):
            with zipfile.ZipFile(wheel) as archive:
                compiled = max(archive.infolist(), key=lambda i: i.file_size)
            out.append({"wheel": wheel.name, "artifact": wheel.parent.name, "wheel_mb": round(wheel.stat().st_size / 1e6, 1),
                        "compiled": compiled.filename, "compiled_mb": round(compiled.file_size / 1e6, 1)})
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("--local", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv, namespace=Args())
    view = _gh("run", "view", args.run, "--json", "headSha,conclusion,url,createdAt")
    report: dict[str, Any] = {"run": view, "jobs": jobs(args.run), "wheels": wheels(args.run)}
    if args.local is not None:
        report["local"] = json.loads(args.local.read_text(encoding="utf-8"))
    text = json.dumps(report, indent=1)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
