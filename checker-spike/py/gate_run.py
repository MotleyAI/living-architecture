"""Item 4, the gate and the index on different checkers: the dangling fixture's counts, the `fixtures/gate` edit cases
under each checker's own baseline, and one SLayer edit judged by every checker. Writes one JSON report; refuses a
SLayer copy whose manifest hash differs.

Usage: gate_run.py --tools BIN_DIR [--slayer DIR] [--out FILE] [--only dangling cases slayer]
       (BIN_DIR holds ty 1.2.0 and pyrefly 1.5.2)
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

import dangling_check
import gate_edit
from corpus import FIXTURES, TRMV_BIN
from measure import runner_args, write_report

CASES = FIXTURES / "gate"
PYPROJECT = """[project]
name = "gate"
version = "0"

[tool.basedpyright]
pythonVersion = "3.12"
typeCheckingMode = "standard"
reportImplicitOverride = "error"
"""
PYREFLY = """preset = "default"
python-version = "3.12"
baseline = "baseline.json"
baseline-matching-mode = "{mode}"

[errors]
missing-override-decorator = "error"
"""
_TY = re.compile(r"^mod\.py:(\d+):\d+: error\[([a-z-]+)\]", re.M)

Shown = list[str]
"""The errors a gate shows on `mod.py` despite its baseline, as `line: rule`."""
Gate = Callable[[Path, Path, bool], Shown]
"""Runs one checker in a case directory: writing its baseline, or checking against it."""


def _basedpyright(root: Path, _tools: Path, write: bool) -> Shown:
    command = [str(TRMV_BIN / "basedpyright"), "--outputjson", *(["--writebaseline"] if write else [])]
    done = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
    report = json.loads(done.stdout[done.stdout.index("{"):])  # `--writebaseline` prints a line before the JSON
    return [f"{d['range']['start']['line'] + 1}: {d.get('rule', '')}" for d in report["generalDiagnostics"]
            if d["severity"] == "error"]


def _ty(root: Path, tools: Path, write: bool) -> Shown:
    command = [str(tools / "ty"), "check", "--output-format", "concise", "--python-version", "3.12",
               "--error", "missing-override-decorator", "--baseline", "baseline.json",
               *(["--update-baseline"] if write else []), "mod.py"]
    done = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
    return [f"{m.group(1)}: {m.group(2)}" for m in _TY.finditer(done.stdout)]


def _pyrefly(mode: str) -> Gate:
    def run(root: Path, tools: Path, write: bool) -> Shown:
        (root / "pyrefly.toml").write_text(PYREFLY.format(mode=mode), encoding="utf-8")
        command = [str(tools / "pyrefly"), "check", "--output-format", "json",
                   *(["--update-baseline"] if write else []), "mod.py"]
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
        return [f"{e['line']}: {e['name']}" for e in json.loads(done.stdout)["errors"] if e["severity"] == "error"]
    return run


GATES: dict[str, Gate] = {
    "basedpyright": _basedpyright,
    "ty": _ty,
    "pyrefly column": _pyrefly("column"),
    "pyrefly column-ordered": _pyrefly("column-ordered"),
    "pyrefly concise-description": _pyrefly("concise-description"),
}


def gate_case(case: Path, gate: Gate, tools: Path) -> dict[str, Shown]:
    """The errors `gate` reports on `case`'s `before.py` with no baseline, and on `after.py` against the baseline it
    wrote for `before.py`."""
    with tempfile.TemporaryDirectory(prefix="gate-case-") as where:
        root = Path(where)
        (root / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
        shutil.copyfile(case / "before.py", root / "mod.py")
        before = gate(root, tools, True)
        shutil.copyfile(case / "after.py", root / "mod.py")
        return {"before": before, "after_shown": gate(root, tools, False)}


def cases(tools: Path) -> dict[str, object]:
    return {case.name: {name: gate_case(case, gate, tools) for name, gate in GATES.items()}
            for case in sorted(p for p in CASES.iterdir() if p.is_dir())}


def main(argv: list[str] | None = None) -> int:
    args = runner_args(argv, __doc__)
    if args.tools is None:
        sys.exit("gate_run.py: --tools is required")
    wanted = set(args.only) or {"dangling", "cases", "slayer"}
    report: dict[str, object] = {}
    if "dangling" in wanted:
        report["dangling"] = dangling_check.check(args.tools)
    if "cases" in wanted:
        report["cases"] = cases(args.tools)
    if "slayer" in wanted:
        report["slayer_edit"] = gate_edit.judge(args.slayer, args.tools, "slayer/core/models.py", 797, "measures",
                                                "measures_x")
    write_report(report, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
