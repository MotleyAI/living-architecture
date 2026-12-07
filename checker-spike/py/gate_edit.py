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
Messages = dict[tuple[str, int], str]
_TY = re.compile(r"^(\S+?):(\d+):\d+: error\[([a-z-]+)\]", re.M)
PATHS = ["slayer", "tests"]
CALL_SPAN = 40
"""How many lines above a keyword the call it belongs to may start."""


class Args(argparse.Namespace):
    tools: Path
    slayer: Path
    out: Path | None
    file: str
    line: int
    old: str
    new: str


def basedpyright(root: Path, _tools: Path, messages: Messages) -> set[Error]:
    done = subprocess.run([str(TRMV_BIN / "basedpyright"), "--outputjson"], cwd=root, capture_output=True, text=True,
                          check=False)
    found: set[Error] = set()
    for d in json.loads(done.stdout)["generalDiagnostics"]:
        if d["severity"] == "error":
            key = (str(Path(d["file"]).relative_to(root)), d["range"]["start"]["line"] + 1)
            found.add((*key, d.get("rule", "")))
            messages[key] = d["message"].splitlines()[0]
    return found


def ty(root: Path, tools: Path, _messages: Messages, *options: str) -> set[Error]:
    done = subprocess.run([str(tools / "ty"), "check", "--output-format", "concise", *options, *PATHS], cwd=root,
                          capture_output=True, text=True, check=False)
    return {(m.group(1), int(m.group(2)), m.group(3)) for m in _TY.finditer(done.stdout)}


def ty_inferred_returns(root: Path, tools: Path, messages: Messages) -> set[Error]:
    return ty(root, tools, messages, "--config", 'analysis.return-type-inference = "always"')


def ty_as_gate(root: Path, tools: Path, messages: Messages) -> set[Error]:
    """ty configured as a gate would be: inferred returns, and a discarded pydantic keyword an error."""
    return ty(root, tools, messages, "--config", 'analysis.return-type-inference = "always"',
              "--error", "pydantic-discarded-extra-argument")


def pyrefly(root: Path, tools: Path, _messages: Messages) -> set[Error]:
    done = subprocess.run([str(tools / "pyrefly"), "check", "--output-format", "json", *PATHS], cwd=root,
                          capture_output=True, text=True, check=False)
    return {(e["path"], e["line"], e["name"]) for e in json.loads(done.stdout)["errors"] if e["severity"] == "error"}


CHECKERS = {"basedpyright": basedpyright, "ty": ty, "ty return-type-inference always": ty_inferred_returns,
            "ty as a gate": ty_as_gate, "pyrefly": pyrefly}


def _classes(lines: list[tuple[str, int]], before: set[Error], new: set[Error], messages: Messages) -> dict[str, int]:
    """basedpyright-only lines by cause: a stale constructor keyword this checker reports at the call's first line
    instead (`pydantic-discarded-extra-argument`, ty), one it reports as no error, a line where this checker already had
    an error (a line-level comparison hides the new one), the rest."""
    had = {(f, n) for f, n, _ in before}
    at_call = sorted((f, n) for f, n, r in new if r == "pydantic-discarded-extra-argument")
    found: Counter[str] = Counter()
    for key in lines:
        if messages[key].startswith("No parameter named"):
            call = next((c for c in at_call if c[0] == key[0] and key[1] - CALL_SPAN <= c[1] <= key[1]), None)
            if call is not None:
                at_call.remove(call)
                found["constructor keyword, reported at the call"] += 1
            else:
                found["constructor keyword, no error"] += 1
        else:
            found["line already had an error" if key in had else "other"] += 1
    return dict(found.most_common())


def judge(slayer: Path, tools: Path, file: str, line: int, old: str, new: str) -> dict[str, object]:
    """Every checker's errors on a scratch copy of `slayer` before and after `old` becomes `new` at `file:line`."""
    check_manifest(slayer)
    with tempfile.TemporaryDirectory(prefix="gate-edit-") as where:
        root = Path(where) / "slayer"
        shutil.copytree(slayer, root, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        messages: Messages = {}
        before = {name: run(root, tools, {}) for name, run in CHECKERS.items()}
        target = root / file
        lines = target.read_text(encoding="utf-8").splitlines(keepends=True)
        lines[line - 1] = lines[line - 1].replace(f" {old}:", f" {new}:", 1)
        target.write_text("".join(lines), encoding="utf-8")
        after = {name: run(root, tools, messages) for name, run in CHECKERS.items()}
    new_errors = {name: after[name] - before[name] for name in CHECKERS}
    reference = {(f, n) for f, n, _ in new_errors["basedpyright"]}
    report: dict[str, object] = {"edit": f"{file}:{line} {old} -> {new}"}
    for name in CHECKERS:
        lines_found = {(f, n) for f, n, _ in new_errors[name]}
        missed = sorted(reference - lines_found)
        entry: dict[str, object] = {
            "before": len(before[name]), "after": len(after[name]), "new": len(new_errors[name]),
            "new_by_rule": dict(Counter(r for _, _, r in new_errors[name]).most_common()),
            "new_files": len({f for f, _, _ in new_errors[name]}),
            "lines_basedpyright_only": len(missed),
            "lines_only_here": len(lines_found - reference)}
        if name != "basedpyright":
            entry["basedpyright_only_by_cause"] = _classes(missed, before[name], new_errors[name], messages)
            entry["basedpyright_only"] = [f"{f}:{n}: {messages[(f, n)]}" for f, n in missed]
        report[name] = entry
    return report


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
    report = judge(args.slayer, args.tools.resolve(), args.file, args.line, args.old, args.new)
    text = json.dumps(report, indent=1)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
