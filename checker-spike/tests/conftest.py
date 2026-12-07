"""Builds the cores once per session and copies the fixtures each test works on."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from collections.abc import Callable
from functools import cache
from pathlib import Path

import pytest
from checker_spike_hook import CHECKER_ENV, MARKER_ENV, RECORD_ENV
from corpus import CHECKERS, CORES, FIXTURES, RUST
from pyo3_server import PyO3LanguageServer
from recorder import LanguageServerLike
from sidecar import SidecarLanguageServer
from trmv.lang import LanguageServer

MATURIN = "maturin==1.16.0"
GIT = ["git", "-c", "user.name=spike", "-c", "user.email=spike@example.invalid", "-c", "commit.gpgsign=false"]


def read(path: Path) -> str:
    """`path`'s text, line breaks kept."""
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def plain_env() -> dict[str, str]:
    """This environment without the shim's variables or `PYTHONPATH`."""
    return {k: v for k, v in os.environ.items() if k not in (CHECKER_ENV, MARKER_ENV, RECORD_ENV, "PYTHONPATH")}


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--slayer", type=Path, default=None, help="the SLayer copy the slayer-marked tests run over")
    parser.addoption("--tools", type=Path, default=None, help="a bin directory holding ty 1.2.0 and pyrefly 1.5.2")


@cache
def rust_build(core: str) -> str | None:
    """Builds `core`'s sidecar; the build's error output when it fails."""
    done = subprocess.run(["cargo", "build", "--release", "--locked", "-p", f"{core}-sidecar"], cwd=RUST / core,
                          capture_output=True, text=True, check=False)
    return None if done.returncode == 0 else done.stderr


def require_core(core: str) -> None:
    error = rust_build(core)
    if error is not None:
        pytest.fail(f"{core} core build failed:\n{error[-4000:]}")


@pytest.fixture(scope="session")
def core_modules(tmp_path_factory: pytest.TempPathFactory) -> Callable[[str], None]:
    """Makes `checker_spike_<core>` importable: its abi3 wheel built and unpacked on `sys.path`."""
    done: set[str] = set()

    def load(core: str) -> None:
        if core in done:
            return
        out = tmp_path_factory.mktemp(f"wheel-{core}")
        built = subprocess.run(["uvx", MATURIN, "build", "--release", "-m", str(RUST / core / "module" / "Cargo.toml"),
                                "-o", str(out)], capture_output=True, text=True, check=False)
        if built.returncode != 0:
            pytest.fail(f"{core} module build failed:\n{built.stderr[-4000:]}")
        site = out / "site"
        with zipfile.ZipFile(next(out.glob("*.whl"))) as wheel:
            wheel.extractall(site)
        sys.path.insert(0, str(site))
        done.add(core)

    return load


@pytest.fixture(scope="module")
def contract_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The contract fixture under a path holding a space and a non-ASCII character."""
    root = tmp_path_factory.mktemp("contract") / "contract root ü"
    shutil.copytree(FIXTURES / "contract", root)
    return root.resolve()


def git_project(source: Path, root: Path) -> Path:
    """`source` copied to `root` and committed, as trmv-refactor expects a checkout."""
    shutil.copytree(source, root)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    subprocess.run([*GIT, "add", "-A", "."], cwd=root, check=True)
    subprocess.run([*GIT, "commit", "-q", "-m", "init"], cwd=root, check=True)
    return root.resolve()


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """`fixtures/project` as a fresh git checkout."""
    return git_project(FIXTURES / "project", tmp_path / "project")


def server_factory(checker: str, binding: str = "sidecar") -> Callable[[Path], LanguageServerLike]:
    """A new language server over a workspace: basedpyright through trmv itself, a core through its sidecar or its
    PyO3 module."""
    if checker == "basedpyright":
        return lambda root: LanguageServer(root)
    require_core(checker)
    if binding == "pyo3":
        return lambda root: PyO3LanguageServer(root, checker=checker)
    return lambda root: SidecarLanguageServer(root, checker=checker)


@pytest.fixture(params=CHECKERS, scope="module")
def checker(request: pytest.FixtureRequest) -> str:
    return request.param


@pytest.fixture(params=CORES, scope="module")
def core(request: pytest.FixtureRequest) -> str:
    return request.param
