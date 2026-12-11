"""The gate's cost (DEV-2628): peak memory and wall time of `trmv-typecheck`, per process, on a scratch git copy of
the SLayer copy (`trmv-typecheck` needs a repository; the copy is a `git archive`), beside the basedpyright CLI alone
and a full `ty check` and `pyrefly check` of the same project. Writes one JSON report; refuses a SLayer copy whose
manifest hash differs.

Usage: typecheck_memory.py --tools BIN_DIR [--slayer DIR] [--out FILE]   (BIN_DIR holds ty 1.2.0 and pyrefly 1.5.2)
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from corpus import TRMV_BIN
from measure import isolated_env, measured_run, runner_args, write_report


def _copy(slayer: Path, where: Path) -> Path:
    """`slayer` copied to `where` as a one-commit git repository, its `.venv` still the symlink."""
    root = where / "slayer"
    shutil.copytree(slayer, root, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    git = ["git", "-C", str(root), "-c", "user.email=spike@localhost", "-c", "user.name=spike"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "-A", "."], check=True, capture_output=True)
    subprocess.run([*git, "commit", "-qm", "snapshot"], check=True)
    return root


def main(argv: list[str] | None = None) -> int:
    args = runner_args(argv, __doc__)
    if args.tools is None:
        sys.exit("typecheck_memory.py: --tools is required")
    runs = {
        "trmv-typecheck": [str(TRMV_BIN / "trmv-typecheck")],
        "basedpyright CLI alone": [str(TRMV_BIN / "basedpyright"), "--outputjson"],
        "ty check": [str(args.tools / "ty"), "check", "--output-format", "concise", "slayer", "tests"],
        "pyrefly check": [str(args.tools / "pyrefly"), "check", "--output-format", "min-text", "slayer", "tests"],
    }
    env = {k: v for k, v in isolated_env().items() if k != "VIRTUAL_ENV"}
    report: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="typecheck-memory-") as where:
        root = _copy(args.slayer, Path(where))
        for name, command in runs.items():
            measured = measured_run(command, cwd=root, env=env)
            report[name] = {
                "exit": measured.exit, "wall_s": measured.wall_s,
                "peak_total_mb": round(measured.memory.peak_total_mb),
                "peak_mb_by_role": {k: round(v) for k, v in measured.memory.peak_by_role.items()},
                "loadavg_before": measured.before.loadavg[0],
            }
    write_report(report, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
