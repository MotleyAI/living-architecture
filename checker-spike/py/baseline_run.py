"""Item 1, the baseline on trmv 0.16.0: per-phase seconds and memory, cold and cache-hit, per run; with `--checker`,
the same runs with the index from a core through the shim (the gate stays basedpyright). Writes one JSON report;
refuses a SLayer copy whose manifest hash differs.

Usage: baseline_run.py [--slayer DIR] [--out FILE] [--runs N] [--only NAME ...] [--checker ty|pyrefly]
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from checker_spike_hook import shim_env
from corpus import REPO, TRMV_BIN
from measure import Measured, isolated_env, measured_run, median_summary, runner_args, warm_read, write_report

MAP = "openspec/changes/dev-1607-rename-columns-to-fields-to-be-consistent-with/rename-map.yaml"
RUNS: dict[str, tuple[str, list[str]]] = {
    "slayer-method": ("slayer", ["rename", "--file", "slayer/storage/base.py", "--symbol",
                                 "StorageBackend.validate_for_save", "--new-name", "validate_before_save",
                                 "--allow-blindspots"]),
    "slayer-map": ("slayer", ["rename-map", "--allow-blindspots", MAP]),
    "repo-member": ("repo", ["--project", ".", "rename", "--file", "trmv/src/trmv/refactor/outcomes.py", "--symbol",
                             "Outcome.finding", "--new-name", "finding_x"]),
}
# Phases a faster checker removes: the language server's start, its exports and probes; `baseline` only if the
# gate moves to it.
REMOVABLE = ("load", "references", "literal-probe")
GATE = ("baseline",)


def _command(argv: list[str]) -> list[str]:
    return [str(TRMV_BIN / "trmv-refactor"), "--timings", *argv]


def _regimes(cwd: Path, argv: list[str], runs: int, checker: str) -> dict[str, list[Measured]]:
    """Per run a cold process (empty `LA_CACHE_DIR`), then a new process hitting that run's index cache; the two
    regimes alternate so machine drift hits both alike."""
    out: dict[str, list[Measured]] = {"cold": [], "cache-hit": []}
    for _ in range(runs):
        with tempfile.TemporaryDirectory() as cache:
            env = shim_env(checker, base=isolated_env(LA_CACHE_DIR=cache))
            out["cold"].append(measured_run(_command(argv), cwd=cwd, env=env))
            out["cache-hit"].append(measured_run(_command(argv), cwd=cwd, env=env))
    return out


def split(phases: dict[str, float]) -> dict[str, float]:
    """The median phases split into what a faster checker can remove, what only a gate move removes, and the rest."""
    total = phases.get("total", 0.0)
    removable = sum(phases.get(p, 0.0) for p in REMOVABLE)
    gate = sum(phases.get(p, 0.0) for p in GATE)
    return {"total": total, "removable": round(removable, 2), "gate": round(gate, 2),
            "not_removable": round(total - removable - gate, 2)}


def main(argv: list[str] | None = None) -> int:
    args = runner_args(argv, __doc__)
    roots = {"slayer": args.slayer, "repo": REPO / "python"}
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True,
                          check=True).stdout.strip()
    report: dict[str, object] = {"head": head, "trmv": str(TRMV_BIN), "checker": args.checker,
                                 "removable": list(REMOVABLE),
                                 "gate": list(GATE), "runs": {}}
    for name, (root, run_argv) in RUNS.items():
        if args.only and name not in args.only:
            continue
        cwd = roots[root]
        warm_read(cwd)
        regimes = _regimes(cwd, run_argv, args.runs, args.checker)
        report["runs"][name] = {  # type: ignore[index]
            "cwd": str(cwd), "command": ["trmv-refactor", "--timings", *run_argv],
            **{regime: {"median": median_summary(found), "split": split(median_summary(found)["phases"]),
                        "each": [m.model_dump(exclude={"stdout", "stderr"}) for m in found]}
               for regime, found in regimes.items()},
        }
    write_report(report, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
