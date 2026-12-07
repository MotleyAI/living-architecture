"""Item 7's smoke cases, standard library only: a core's PyO3 module and its sidecar export the contract fixture and
report one file's diagnostics; both answers must equal each other and the committed `fixtures/smoke/<core>.json`.
Paths are written relative to the fixture, and paths outside it by their last two parts.

Usage: smoke.py CORE [--write]   (the module importable, `checker-spike-<core>` on PATH)
"""

from __future__ import annotations

import argparse
import importlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SPIKE = Path(__file__).resolve().parent.parent
FIXTURE = SPIKE / "fixtures" / "contract"
GOLDENS = SPIKE / "fixtures" / "smoke"
NAMES = ["Base", "render", "label", "Kid", "models", "args", "kwargs", "size", "scale"]


def _requests(root: Path) -> list[tuple[str, dict[str, Any]]]:
    files = sorted(p for p in root.rglob("*.py"))
    opens = [("open", {"path": str(p), "text": p.read_bytes().decode("utf-8"), "version": 1}) for p in files]
    return [*opens, ("export", {"names": NAMES, "files": [str(p) for p in files], "facts": [], "members": []}),
            ("diagnostics", {"path": str(root / "pkg" / "broken.py")})]


def _relative(value: Any, root: str) -> Any:
    if isinstance(value, dict):
        return {k: _relative(v, root) for k, v in value.items()}
    if isinstance(value, list):
        return [_relative(v, root) for v in value]
    if isinstance(value, str) and value.startswith("/") and Path(value).suffix in (".py", ".pyi"):
        path = Path(value)
        return path.relative_to(root).as_posix() if value.startswith(root) else "/".join(path.parts[-2:])
    return value


def via_module(core: str, root: Path) -> list[Any]:
    module = importlib.import_module(f"checker_spike_{core}")
    session = module.Core(str(root))
    return [session.call(method, params) for method, params in _requests(root)]


def via_sidecar(core: str, root: Path) -> list[Any]:
    binary = shutil.which(f"checker-spike-{core}")
    if binary is None:
        raise SystemExit(f"checker-spike-{core} is not on PATH")
    lines = [json.dumps({"id": 0, "method": "initialize", "params": {"workspace": str(root)}})]
    lines += [json.dumps({"id": i + 1, "method": m, "params": p}) for i, (m, p) in enumerate(_requests(root))]
    lines.append(json.dumps({"id": len(lines), "method": "shutdown"}))
    done = subprocess.run([binary], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
    answers = [json.loads(line) for line in done.stdout.splitlines()]
    return [a.get("result", a.get("error")) for a in answers[1:-1]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="smoke-") as where:
        root = Path(where).resolve() / "contract"
        shutil.copytree(FIXTURE, root)
        module = _relative(via_module(args.core, root), str(root))
        sidecar = _relative(via_sidecar(args.core, root), str(root))
    golden = GOLDENS / f"{args.core}.json"
    if args.write:
        golden.parent.mkdir(parents=True, exist_ok=True)
        golden.write_text(json.dumps(module, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    expected = json.loads(golden.read_text(encoding="utf-8"))
    report = {"core": args.core, "platform": sys.platform, "module_is_sidecar": module == sidecar,
              "module_is_golden": module == expected, "occurrences": len(module[-2]["occurrences"])}
    print(json.dumps(report))
    return 0 if report["module_is_sidecar"] and report["module_is_golden"] else 1


if __name__ == "__main__":
    sys.exit(main())
