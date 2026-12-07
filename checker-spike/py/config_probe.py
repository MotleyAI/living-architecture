"""Item 5: which checker runs the project's interpreter, and with what. Each scenario is a scratch project whose
interpreters are logging wrappers around a real venv's; each checker opens a file and asks a diagnostic, and every
wrapper invocation is recorded. Prints one JSON report.

Usage: config_probe.py --tools BIN_DIR [--out FILE]   (BIN_DIR holds ty 1.2.0 and pyrefly 1.5.2)
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path

from corpus import RUST, TRMV_BIN
from sidecar import SidecarLanguageServer
from trmv.lang import LanguageServer
from trmv.refactor.index_cache import fingerprint

WRAPPER = """#!/bin/bash
echo "$0 $*" >> {log}
exec -a "$0" {real} "$@"
"""
SOURCE = "import attrs_probe\n\nx: str = attrs_probe.VALUE\n"
SCENARIOS: dict[str, tuple[str, str | None, bool, bool]] = {
    "project .venv, no config": ("", ".venv", False, False),
    "basedpyright venvPath/venv": ('[tool.basedpyright]\nvenvPath = "."\nvenv = "env"\n', "env", False, False),
    "no venv, python on PATH": ("", None, True, False),
    "project .venv, VIRTUAL_ENV names another venv": ("", ".venv", False, True),
}
"""name: (pyproject's checker section, the project venv's directory, a python on PATH, VIRTUAL_ENV set to another
venv without the probe module). VIRTUAL_ENV and CONDA_PREFIX are cleared otherwise."""


class Args(argparse.Namespace):
    tools: Path
    out: Path | None


def _venv(where: Path, log: Path) -> None:
    """A venv at `where` whose interpreters log each call to `log`, with one installed module."""
    subprocess.run(["uv", "venv", "-q", "-p", "3.12", str(where)], check=True)
    site = next((where / "lib").glob("python3*/site-packages"))
    (site / "attrs_probe.py").write_text("VALUE = 1\n", encoding="utf-8")
    real = (where / "bin" / "python").resolve()
    for name in ("python", "python3", "python3.12"):
        target = where / "bin" / name
        target.unlink(missing_ok=True)
        target.write_text(WRAPPER.format(log=log, real=real), encoding="utf-8")
        target.chmod(0o755)


def _lsp(server: Callable[[Path], LanguageServer | SidecarLanguageServer]) -> Callable[[Path, Path], object]:
    def run(root: Path, _tools: Path) -> object:
        path = root / "mod.py"
        with server(root) as session:
            session.open(path, SOURCE)
            return [d.message for d in session.diagnostics(path)]
    return run


def _cli(argv: Callable[[Path], list[str]]) -> Callable[[Path, Path], object]:
    def run(root: Path, tools: Path) -> object:
        done = subprocess.run(argv(tools), cwd=root, capture_output=True, text=True, check=False)
        return [line for line in done.stdout.splitlines() if "mod.py" in line]
    return run


CHECKERS: dict[str, Callable[[Path, Path], object]] = {
    "trmv index fingerprint": lambda root, _tools: fingerprint(root)[:12],
    "basedpyright language server (trmv)": _lsp(LanguageServer),
    "basedpyright CLI": _cli(lambda _t: [str(TRMV_BIN / "basedpyright"), "mod.py"]),
    "ty CLI": _cli(lambda t: [str(t / "ty"), "check", "--output-format", "concise", "mod.py"]),
    "pyrefly CLI": _cli(lambda t: [str(t / "pyrefly"), "check", "--output-format", "min-text", "mod.py"]),
    "ty core": _lsp(lambda root: SidecarLanguageServer(root, checker="ty")),
    "pyrefly core": _lsp(lambda root: SidecarLanguageServer(root, checker="pyrefly")),
}


def scenario(config: str, venv: str | None, path_python: bool, other_venv: bool, tools: Path) -> dict[str, object]:
    out: dict[str, object] = {}
    with tempfile.TemporaryDirectory(prefix="config-probe-") as where:
        root = Path(where) / "project"
        root.mkdir()
        log = Path(where) / "calls.log"
        (root / "pyproject.toml").write_text(f'[project]\nname = "probe"\nversion = "0"\n\n{config}', encoding="utf-8")
        (root / "mod.py").write_text(SOURCE, encoding="utf-8")
        if venv is not None:
            _venv(root / venv, log)
        saved = {k: os.environ.get(k) for k in ("PATH", "VIRTUAL_ENV", "CONDA_PREFIX")}
        for key in ("VIRTUAL_ENV", "CONDA_PREFIX"):
            os.environ.pop(key, None)
        path = "/usr/bin:/bin"
        if path_python:
            _venv(Path(where) / "pathenv", log)
            path = f"{Path(where) / 'pathenv' / 'bin'}:{path}"
        if other_venv:
            _venv(Path(where) / "other", log)
            (next((Path(where) / "other" / "lib").glob("python3*/site-packages")) / "attrs_probe.py").unlink()
            os.environ["VIRTUAL_ENV"] = str(Path(where) / "other")
        os.environ["PATH"] = path
        try:
            for name, run in CHECKERS.items():
                log.write_text("", encoding="utf-8")
                answer = run(root, tools)
                calls = [line.replace(where, "<tmp>") for line in log.read_text(encoding="utf-8").splitlines()]
                out[name] = {"interpreter_calls": calls, "answer": answer}
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
    return out


MATURIN = "maturin==1.16.0"
PYO3_PROBE = """import json, sys
import checker_spike_{core} as m
core = m.Core(sys.argv[1])
core.call("open", {{"path": sys.argv[2], "text": open(sys.argv[2]).read(), "version": 1}})
print(json.dumps([d["message"] for d in core.call("diagnostics", {{"path": sys.argv[2]}})]))
"""


def installed(core: str) -> dict[str, object]:
    """Which environment a core resolves against when it sits in a tool venv (as trmv's would): the project's `.venv`
    gives `attrs_probe.VALUE` an int, the tool venv a str."""
    out: dict[str, object] = {}
    with tempfile.TemporaryDirectory(prefix="config-installed-") as where:
        root, tool = Path(where) / "project", Path(where) / "tool"
        root.mkdir()
        (root / "pyproject.toml").write_text('[project]\nname = "probe"\nversion = "0"\n', encoding="utf-8")
        (root / "mod.py").write_text(SOURCE, encoding="utf-8")
        for venv, value in ((root / ".venv", "1"), (tool, '"s"')):
            subprocess.run(["uv", "venv", "-q", "-p", "3.12", str(venv)], check=True)
            site = next((venv / "lib").glob("python3*/site-packages"))
            (site / "attrs_probe.py").write_text(f"VALUE = {value}\n", encoding="utf-8")
        binary = tool / "bin" / f"checker-spike-{core}"
        shutil.copy(RUST / core / "target" / "release" / f"checker-spike-{core}", binary)
        saved = {k: os.environ.pop(k) for k in ("VIRTUAL_ENV", "CONDA_PREFIX") if k in os.environ}
        try:
            with SidecarLanguageServer(root, checker=core, command=[str(binary)]) as session:
                session.open(root / "mod.py", SOURCE)
                out["sidecar in the tool venv's bin"] = [d.message for d in session.diagnostics(root / "mod.py")]
        finally:
            os.environ.update(saved)
        wheels = Path(where) / "wheels"
        subprocess.run(["uvx", MATURIN, "build", "--release", "-q", "-m", str(RUST / core / "module" / "Cargo.toml"),
                        "-o", str(wheels)], check=True, capture_output=True)
        with zipfile.ZipFile(next(wheels.glob("*.whl"))) as wheel:
            wheel.extractall(next((tool / "lib").glob("python3*/site-packages")))
        env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONPATH")}
        done = subprocess.run([str(tool / "bin" / "python"), "-c", PYO3_PROBE.format(core=core), str(root),
                               str(root / "mod.py")], env=env, capture_output=True, text=True, check=False)
        out["PyO3 module run by the tool venv's python"] = json.loads(done.stdout) if done.returncode == 0 else done.stderr
    return out


VERSION_SOURCE = "import sys\nif sys.version_info >= (3, 12):\n    x: int = \"\"\n"


def version(tools: Path) -> dict[str, object]:
    """Whether each checker sees a 3.12-only error in a project with `requires-python = ">=3.10"` and a 3.12 `.venv`:
    reported means it checks as 3.12."""
    with tempfile.TemporaryDirectory(prefix="config-version-") as where:
        root = Path(where)
        (root / "pyproject.toml").write_text('[project]\nname = "probe"\nversion = "0"\nrequires-python = ">=3.10"\n',
                                             encoding="utf-8")
        (root / "mod.py").write_text(VERSION_SOURCE, encoding="utf-8")
        subprocess.run(["uv", "venv", "-q", "-p", "3.12", str(root / ".venv")], check=True)
        env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "CONDA_PREFIX")}
        runs = {"basedpyright CLI": [str(TRMV_BIN / "basedpyright"), "mod.py"],
                "ty CLI": [str(tools / "ty"), "check", "mod.py"],
                "pyrefly CLI": [str(tools / "pyrefly"), "check", "--preset", "default", "mod.py"]}
        out: dict[str, object] = {}
        for name, command in runs.items():
            done = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, check=False)
            out[name] = "checks as 3.12" if done.returncode else "checks below 3.12"
        return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv, namespace=Args())
    tools = args.tools.resolve()
    report: dict[str, object] = {name: scenario(*spec, tools) for name, spec in SCENARIOS.items()}
    report["installed in a tool venv"] = {core: installed(core) for core in ("ty", "pyrefly")}
    report["python version with requires-python >=3.10 and a 3.12 venv"] = version(tools)
    text = json.dumps(report, indent=1)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
