"""A differential report read for one core: one line per run whose output differs from basedpyright's (exit, edits,
findings), or with `--case`, every differing field of the matching runs in full.

Usage: differential_summary.py REPORT CORE [--part corpus|slayer] [--skip TEXT ...] [--case TEXT]
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

_PROGRESS = ("[", "Renaming", "DRY-RUN", "APPLIED", "  ", "Nothing", "timing:")


class Args(argparse.Namespace):
    report: Path
    core: str
    part: str
    skip: list[str]
    case: str | None


def _changed(a: Sequence[str], b: Sequence[str]) -> list[str]:
    return [line for line in difflib.unified_diff(a, b, lineterm="", n=0)
            if line[:1] in "+-" and not line.startswith(("---", "+++"))]


def brief(run: dict[str, Any], core: str) -> str | None:
    parts: list[str] = []
    for d in run.get(core, {}).get("output", []):
        if d["field"] == "exit":
            parts.append(f"exit {d['a']} -> {d['b']}")
        elif d["field"] == "findings":
            lines = [x for x in _changed(d["a"] or [], d["b"] or []) if not x[1:].startswith(_PROGRESS)]
            parts.append("findings: " + " | ".join(x[:150] for x in lines[:4]))
        elif d["field"] in ("edits", "files"):
            lines = _changed((d["a"] or "").splitlines(), (d["b"] or "").splitlines())
            parts.append(f"{d['field']} {d['key']}: " + " | ".join(x[:110] for x in lines[2:6]))
    return " ;; ".join(parts) if parts else None


def full(run: dict[str, Any], core: str) -> None:
    print(f"===== {run['id']}")
    for d in run.get(core, {}).get("output", []):
        if d["field"] == "findings":
            print("  findings:\n    " + "\n    ".join(_changed(d["a"] or [], d["b"] or [])))
        elif d["field"] in ("edits", "files"):
            lines = _changed((d["a"] or "").splitlines(), (d["b"] or "").splitlines())
            print(f"  {d['field']} {d['key']}:\n    " + "\n    ".join(lines))
        elif d["field"] == "diagnostics":
            located = lambda found: [(x["path"], x["start"], x["code"]) for x in found][:8]
            print(f"  diagnostics ({d['kind']}): basedpyright {located(d['a'])}\n    {core} {located(d['b'])}")
        else:
            print(f"  {d['field']}: {d['a']} -> {d['b']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("core")
    parser.add_argument("--part", default="corpus", choices=("corpus", "slayer"))
    parser.add_argument("--skip", nargs="*", default=[])
    parser.add_argument("--case", default=None)
    args = parser.parse_args(argv, namespace=Args())
    report = json.loads(args.report.read_text(encoding="utf-8"))[args.part]
    runs = report["cases"] if args.part == "corpus" else report["runs"]
    for run in runs:
        if any(s in run["id"] for s in args.skip):
            continue
        if args.case is not None:
            if args.case in run["id"] and run.get(args.core, {}).get("output"):
                full(run, args.core)
        elif (line := brief(run, args.core)) is not None:
            print(f"{run['id']} :: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
