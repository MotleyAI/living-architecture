"""Item 1, why the checker's share differs between runs: each baseline run once more, cold and recorded, with every
language-server request's size, its time, and the part of it spent waiting on basedpyright. Writes one JSON report;
refuses a SLayer copy whose manifest hash differs.

Usage: share_run.py [--slayer DIR] [--out FILE] [--only NAME ...]
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from baseline_run import RUNS
from corpus import REPO
from measure import runner_args, write_report
from recorder import read_transcript
from runs import run_command


def _summary(transcript: Path) -> dict[str, Any]:
    calls: list[dict[str, Any]] = []
    totals: dict[str, dict[str, float]] = {}
    for session in read_transcript(transcript).sessions:
        for call in session.calls:
            total = totals.setdefault(call.method, {"calls": 0, "seconds": 0.0, "server_seconds": 0.0})
            total["calls"] += 1
            total["seconds"] += call.seconds or 0.0
            total["server_seconds"] += call.server_seconds or 0.0
            if call.method != "export":
                continue
            request, answer = call.args["request"], call.answer or {}
            calls.append({"names": len(request["names"]), "files": len(request["files"]),
                          "facts": len(request["facts"]), "members": len(request["members"]),
                          "occurrences": len(answer.get("occurrences", [])), "followed": len(answer.get("followed", [])),
                          "answer_mb": round(len(json.dumps(answer)) / 1e6, 2), "seconds": call.seconds,
                          "server_seconds": call.server_seconds})
    return {"by_method": {m: {k: round(v, 2) for k, v in t.items()} for m, t in totals.items()},
            "exports": sorted(calls, key=lambda c: -(c["seconds"] or 0))[:20], "export_calls": len(calls)}


def main(argv: list[str] | None = None) -> int:
    args = runner_args(argv, __doc__)
    roots = {"slayer": args.slayer, "repo": REPO / "python"}
    report: dict[str, Any] = {"runs": {}}
    with tempfile.TemporaryDirectory() as scratch:
        for name, (root, run_argv) in RUNS.items():
            if args.only and name not in args.only:
                continue
            done = run_command(["trmv-refactor", "--timings", *run_argv], cwd=roots[root], checker="basedpyright",
                               scratch=Path(scratch) / name)
            phases = [line for line in done.stderr.splitlines() if line.startswith("timing:")]
            report["runs"][name] = {"exit": done.exit, "timings": phases, **_summary(done.transcript)}
    write_report(report, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
