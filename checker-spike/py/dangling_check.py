"""Counts the dangling references each checker configuration reports on `fixtures/dangling`, against DEV-2327's
recorded counts. Prints one JSON report; exits 0 iff every count matches.

Usage: dangling_check.py --tools BIN_DIR [--out FILE]   (BIN_DIR holds ty 1.2.0 and pyrefly 1.5.2)
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from corpus import FIXTURES, TRMV_BIN

FIXTURE = FIXTURES / "dangling"
REFERENCES = (9, 13, 17, 21, 25, 30)
BASEDPYRIGHT_CONFIG = '\n[tool.basedpyright]\npythonVersion = "3.12"\ntypeCheckingMode = "standard"\n'
CONCISE = re.compile(r"^pkg/use\.py:(\d+):\d+: error")


class Config(argparse.Namespace):
    tools: Path
    out: Path | None


def _basedpyright(root: Path, _tools: Path) -> list[int]:
    (root / "pyproject.toml").write_text((root / "pyproject.toml").read_text() + BASEDPYRIGHT_CONFIG, encoding="utf-8")
    done = subprocess.run([str(TRMV_BIN / "basedpyright"), "--outputjson", "-p", str(root)], cwd=root,
                          capture_output=True, text=True, check=False)
    found = json.loads(done.stdout)["generalDiagnostics"]
    return [d["range"]["start"]["line"] + 1 for d in found
            if d["severity"] == "error" and Path(d["file"]).name == "use.py" and d.get("rule") == "reportAttributeAccessIssue"]


def _pyrefly(preset: str | None):
    def run(root: Path, tools: Path) -> list[int]:
        command = [str(tools / "pyrefly"), "check", "--output-format", "json", *(["--preset", preset] if preset else [])]
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
        return [e["line"] for e in json.loads(done.stdout)["errors"]
                if e["severity"] == "error" and e["path"] == "pkg/use.py"]
    return run


def _ty(inference: str | None):
    def run(root: Path, tools: Path) -> list[int]:
        extra = ["-c", f'analysis.return-type-inference="{inference}"'] if inference else []
        done = subprocess.run([str(tools / "ty"), "check", "--output-format", "concise", *extra], cwd=root,
                              capture_output=True, text=True, check=False)
        return [int(m.group(1)) for line in done.stdout.splitlines() if (m := CONCISE.match(line))]
    return run


RUNS = {
    "basedpyright 1.40.2 standard": (_basedpyright, 5),
    "pyrefly 1.5.2 no config": (_pyrefly(None), 0),
    "pyrefly 1.5.2 --preset default": (_pyrefly("default"), 5),
    "ty 1.2.0 default": (_ty(None), 4),
    'ty 1.2.0 return-type-inference = "always"': (_ty("always"), 5),
}


def check(tools: Path) -> dict[str, object]:
    """Each configuration's reported reference lines and whether their count is the recorded one."""
    runs: dict[str, object] = {}
    for label, (run, expected) in RUNS.items():
        with tempfile.TemporaryDirectory() as where:
            root = Path(where) / "dangling"
            shutil.copytree(FIXTURE, root)
            lines = sorted(set(run(root, tools)) & set(REFERENCES))
        runs[label] = {"lines": lines, "count": len(lines), "expected": expected, "ok": len(lines) == expected}
    return {"references": list(REFERENCES), "runs": runs, "ok": all(r["ok"] for r in runs.values())}  # type: ignore[index]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv, namespace=Config())
    report = check(args.tools.resolve())
    text = json.dumps(report, indent=1)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
