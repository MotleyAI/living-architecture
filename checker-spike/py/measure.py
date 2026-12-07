"""One measured command run: wall time, `--timings` phases, the process tree's memory by role, the machine's state
before and after; and the runners' shared command line."""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from corpus import CHECKERS, SLAYER, check_manifest, py_files
from pydantic import BaseModel
from sampler import MachineState, MemoryReport, ProcessTreeSampler, default_role, machine_state

_TIMING = re.compile(r"^timing: (\S+) ([\d.]+)s$")


class RunnerArgs(argparse.Namespace):
    slayer: Path
    out: Path | None
    runs: int
    only: list[str]
    tools: Path | None
    transcript: Path | None
    checker: str


def runner_args(argv: list[str] | None, doc: str | None) -> RunnerArgs:
    """The runners' `--slayer`, `--out`, `--runs`, `--only`, `--tools` (the directory holding ty and pyrefly) and
    `--transcript` (a recorded session to reuse) and `--checker` (the index's checker, through the shim), the SLayer
    copy's manifest checked (`ManifestMismatch`)."""
    parser = argparse.ArgumentParser(description=doc)
    parser.add_argument("--tools", type=Path, default=None)
    parser.add_argument("--transcript", type=Path, default=None)
    parser.add_argument("--checker", choices=CHECKERS, default="basedpyright")
    parser.add_argument("--slayer", type=Path, default=SLAYER)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--only", nargs="*", default=[], help="the runs to make (default: all)")
    args = parser.parse_args(argv, namespace=RunnerArgs())
    args.slayer = args.slayer.resolve()
    if args.tools is not None:
        args.tools = args.tools.resolve()
    check_manifest(args.slayer)
    return args


def write_report(report: dict[str, Any], out: Path | None) -> None:
    text = json.dumps(report, indent=1)
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    print(text)


def phases(stderr: str) -> dict[str, float]:
    """`--timings`' `timing: PHASE SECONDSs` lines by phase."""
    return {m.group(1): float(m.group(2)) for line in stderr.splitlines() if (m := _TIMING.match(line.strip()))}


def spike_role(cmdline: list[str]) -> str:
    """`default_role`, with node split into `checker` (the language server) and `gate` (the type-check CLI)."""
    role = default_role(cmdline)
    if role == "node":
        return "checker" if any("langserver" in a for a in cmdline) else "gate"
    return role


def warm_read(root: Path) -> int:
    """Reads every `.py` file under `root` once (an untimed pass, so the page cache holds them); their count."""
    files = py_files(root)
    for rel in files:
        (root / rel).read_bytes()
    return len(files)


class Measured(BaseModel):
    exit: int
    wall_s: float
    phases: dict[str, float]
    memory: MemoryReport
    before: MachineState
    after: MachineState
    stdout_lines: int
    stdout: str = ""
    stderr: str = ""


def measured_run(command: list[str], *, cwd: Path, env: dict[str, str],
                 role: Callable[[list[str]], str] = spike_role, keep_output: bool = False) -> Measured:
    before = machine_state()
    started = time.monotonic()
    proc = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    sampler = ProcessTreeSampler(proc.pid, role=role)
    sampler.start()
    stdout, stderr = proc.communicate()
    wall = time.monotonic() - started
    memory = sampler.stop()
    return Measured(exit=proc.returncode, wall_s=round(wall, 2), phases=phases(stderr), memory=memory, before=before,
                    after=machine_state(), stdout_lines=len(stdout.splitlines()),
                    stdout=stdout if keep_output else "", stderr=stderr if keep_output else "")


def median_summary(runs: list[Measured]) -> dict[str, Any]:
    """Medians over `runs` of each phase, the wall time and each role's peak memory, plus the peak total."""
    names = sorted({k for r in runs for k in r.phases})
    roles = sorted({k for r in runs for k in r.memory.peak_by_role})
    return {
        "runs": len(runs),
        "wall_s": statistics.median(r.wall_s for r in runs),
        "phases": {n: round(statistics.median(r.phases.get(n, 0.0) for r in runs), 2) for n in names},
        "peak_mb_by_role": {k: round(statistics.median(r.memory.peak_by_role.get(k, 0.0) for r in runs), 1)
                            for k in roles},
        "peak_total_mb": round(statistics.median(r.memory.peak_total_mb for r in runs), 1),
        "loadavg_before": [r.before.loadavg[0] for r in runs],
    }


def isolated_env(**extra: str) -> dict[str, str]:
    """This environment without `PYTHONPATH` or the shim's variables, plus `extra`."""
    dropped = ("PYTHONPATH", "CHECKER_SPIKE", "CHECKER_SPIKE_MARKER", "CHECKER_SPIKE_RECORD", "LA_CACHE_DIR")
    return {**{k: v for k, v in os.environ.items() if k not in dropped}, **extra}
