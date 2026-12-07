"""Item 7, the licence notices to ship: per core, every crate the module and the sidecar link (normal dependencies,
on Linux x86_64), grouped by licence expression, and the data each checker bundles. Prints one JSON report.

Usage: licences.py [--out FILE]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from corpus import CORES, RUST

ROOTS = {"ty": ("ty-module", "ty-sidecar"), "pyrefly": ("pyrefly-module", "pyrefly-sidecar")}


class Args(argparse.Namespace):
    out: Path | None


def linked(core: str) -> dict[str, Any]:
    """The crates reachable from the core's module and sidecar through normal dependencies, by licence."""
    meta = json.loads(subprocess.run(
        ["cargo", "metadata", "--format-version", "1", "--locked", "--filter-platform", "x86_64-unknown-linux-gnu"],
        cwd=RUST / core, capture_output=True, text=True, check=True).stdout)
    packages = {p["id"]: p for p in meta["packages"]}
    nodes = {n["id"]: n for n in meta["resolve"]["nodes"]}
    todo = [pid for pid, p in packages.items() if p["name"] in ROOTS[core]]
    seen: set[str] = set()
    while todo:
        pid = todo.pop()
        if pid in seen:
            continue
        seen.add(pid)
        for dep in nodes[pid]["deps"]:
            if any(k["kind"] is None for k in dep["dep_kinds"]):
                todo.append(dep["pkg"])
    by_licence: dict[str, list[str]] = defaultdict(list)
    for pid in seen:
        package = packages[pid]
        if package["source"] is None and package["name"] in (*ROOTS[core], f"{core}-core", "checker-spike-contract"):
            continue
        by_licence[package.get("license") or f"file: {package.get('license_file')}"].append(package["name"])
    return {"crates": sum(len(v) for v in by_licence.values()),
            "by_licence": {k: sorted(v) for k, v in sorted(by_licence.items(), key=lambda kv: -len(kv[1]))}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv, namespace=Args())
    report = {core: linked(core) for core in CORES}
    text = json.dumps(report, indent=1)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
