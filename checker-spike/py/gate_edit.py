"""Item 4, one edit judged by each checker as a gate: the SLayer copy copied to scratch, every checker's errors counted
before and after one declaration is renamed in place (no reference follows), the new errors compared by line. Writes
one JSON report; refuses a SLayer copy whose manifest hash differs.

Usage: gate_edit.py --tools BIN_DIR [--slayer DIR] [--out FILE] [--file REL --line N --old NAME --new NAME]
       (BIN_DIR holds ty 1.2.0 and pyrefly 1.5.2; default edit: SlayerModel.measures at slayer/core/models.py:797)
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from corpus import SLAYER, TRMV_BIN, check_manifest

Error = tuple[str, int, str]
_TY = re.compile(r"^(\S+?):(\d+):\d+: error\[([a-z-]+)\]", re.M)
PATHS = ["slayer", "tests"]


class Args(argparse.Namespace):
    tools: Path
    slayer: Path
    out: Path | None
    file: str
    line: int
    old: str
    new: str


def basedpyright(root: Path, _tools: Path) -> set[Error]:
    done = subprocess.run([str(TRMV_BIN / "basedpyright"), "--outputjson"], cwd=root, capture_output=True, text=True,
                          check=False)
    return {(str(Path(d["file"]).relative_to(root)), d["range"]["start"]["line"] + 1, d.get("rule", ""))
            for d in json.loads(done.stdout)["generalDiagnostics"] if d["severity"] == "error"}


def ty(root: Path, tools: Path) -> set[Error]:
    done = subprocess.run([str(tools / "ty"), "check", "--output-format", "concise", *PATHS], cwd=root,
                          capture_output=True, text=True, check=False)
    return {(m.group(1), int(m.group(2)), m.group(3)) for m in _TY.finditer(done.stdout)}


def pyrefly(root: Path, tools: Path) -> set[Error]:
    done = subprocess.run([str(tools / "pyrefly"), "check", "--output-format", "json", *PATHS], cwd=root,
                          capture_output=True, text=True, check=False)
    return {(e["path"], e["line"], e["name"]) for e in json.loads(done.stdout)["errors"] if e["severity"] == "error"}


CHECKERS = {"basedpyright": basedpyright, "ty": ty, "pyrefly": pyrefly}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--slayer", type=Path, default=SLAYER)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--file", default="slayer/core/models.py")
    parser.add_argument("--line", type=int, default=797)
    parser.add_argument("--old", default="measures")
    parser.add_argument("--new", default="measures_x")
    args = parser.parse_args(argv, namespace=Args())
    check_manifest(args.slayer)
    with tempfile.TemporaryDirectory(prefix="gate-edit-") as where:
        root = Path(where) / "slayer"
        shutil.copytree(args.slayer, root, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        before = {name: run(root, args.tools.resolve()) for name, run in CHECKERS.items()}
        target = root / args.file
        lines = target.read_text(encoding="utf-8").splitlines(keepends=True)
        lines[args.line - 1] = lines[args.line - 1].replace(f" {args.old}:", f" {args.new}:", 1)
        target.write_text("".join(lines), encoding="utf-8")
        after = {name: run(root, args.tools.resolve()) for name, run in CHECKERS.items()}
    new = {name: after[name] - before[name] for name in CHECKERS}
    reference = {(f, n) for f, n, _ in new["basedpyright"]}
    report: dict[str, object] = {"edit": f"{args.file}:{args.line} {args.old} -> {args.new}"}
    for name in CHECKERS:
        lines_found = {(f, n) for f, n, _ in new[name]}
        report[name] = {"before": len(before[name]), "after": len(after[name]), "new": len(new[name]),
                        "new_by_rule": dict(Counter(r for _, _, r in new[name]).most_common()),
                        "new_files": len({f for f, _, _ in new[name]}),
                        "lines_basedpyright_only": len(reference - lines_found),
                        "lines_only_here": len(lines_found - reference)}
    text = json.dumps(report, indent=1)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
