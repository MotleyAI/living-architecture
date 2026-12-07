"""Item 8: the ty core's output at two pins, compared run by run. Reads two differential reports (`differential_run.py
--cores ty`), each holding every run's differences from basedpyright, and lists the runs where those differences are
not the same at both pins. Prints one JSON report.

Usage: bump_compare.py OLD_REPORT NEW_CORPUS_REPORT NEW_SLAYER_REPORT [--out FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


class Args(argparse.Namespace):
    old: Path
    new_corpus: Path
    new_slayer: Path
    out: Path | None


def _differences(runs: list[dict[str, Any]]) -> dict[str, str]:
    return {run["id"]: json.dumps(run.get("ty", {}).get("output"), sort_keys=True) for run in runs}


def compare(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> dict[str, Any]:
    before, after = _differences(old), _differences(new)
    changed = sorted(k for k in after if before.get(k) != after[k])
    return {"runs": len(after), "same_at_both_pins": len(after) - len(changed), "changed": changed,
            "missing_at_old_pin": sorted(set(after) - set(before))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new_corpus", type=Path)
    parser.add_argument("new_slayer", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv, namespace=Args())
    old = json.loads(args.old.read_text(encoding="utf-8"))
    report = {
        "corpus": compare(old["corpus"]["cases"], json.loads(args.new_corpus.read_text(encoding="utf-8"))["corpus"]["cases"]),
        "slayer": compare(old["slayer"]["runs"], json.loads(args.new_slayer.read_text(encoding="utf-8"))["slayer"]["runs"]),
    }
    text = json.dumps(report, indent=1)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
