"""The stealth private OpenSpec store against the real OpenSpec CLI (`openspec` on PATH)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from living_architecture.contract import config_file
from trmv.config import current_format

pytestmark = pytest.mark.integration


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    """An environment whose home, data folder and git identity are the test's own."""
    assert shutil.which("openspec"), "the OpenSpec CLI is not on PATH"
    root = tmp_path.resolve()
    (root / "home").mkdir()
    identity = {
        f"GIT_{role}_{field}": value
        for role in ("AUTHOR", "COMMITTER")
        for field, value in (("NAME", "Integration"), ("EMAIL", "integration@example.invalid"))
    }
    return {
        "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(root / "home"),
        "XDG_DATA_HOME": str(root / "data"),
        "OPENSPEC_TELEMETRY": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        **identity,
    }


def _run(env: dict[str, str], cwd: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, check=False)


@pytest.fixture
def repo(tmp_path: Path, env: dict[str, str]) -> Path:
    """A stealth repo with `openspec: true` that tracks no `openspec/`."""
    root = tmp_path.resolve() / "repo"
    root.mkdir()
    (root / "README.md").write_text("demo\n", encoding="utf-8")
    for argv in (["init", "-q", "-b", "main"], ["add", "README.md"], ["commit", "-q", "-m", "init"]):
        subprocess.run(["git", *argv], cwd=root, env=env, check=True, capture_output=True)
    stealth = root / ".git" / "living-architecture" / config_file()
    stealth.parent.mkdir()
    stealth.write_text(f"format: {current_format(config_file())}\ntracker: none\nopenspec: true\n", encoding="utf-8")
    return root


def _value(env: dict[str, str], repo: Path, key: str) -> str:
    proc = _run(env, repo, "la-config", "get", key)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def _set_up_store(env: dict[str, str], repo: Path) -> tuple[str, Path]:
    """Run the store setup of `/la:openspec-init`; the store's id and path."""
    store_id, path = _value(env, repo, "openspec_store"), _value(env, repo, "openspec_store_path")
    assert path
    proc = _run(env, repo, "openspec", "store", "setup", store_id, "--path", path, "--init-git")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return store_id, Path(path)


def _listing(repo: Path) -> dict[str, bytes | None]:
    """The working tree and la's stealth directory: a file's bytes, None for a directory."""
    stealth = repo / ".git" / "living-architecture"
    paths = [p for p in repo.rglob("*") if p.relative_to(repo).parts[0] != ".git" or stealth in (p, *p.parents)]
    return {str(p.relative_to(repo)): p.read_bytes() if p.is_file() else None for p in paths}


def test_the_cli_accepts_the_store(env: dict[str, str], repo: Path) -> None:
    before = _listing(repo)
    store_id, _ = _set_up_store(env, repo)
    doctor = _run(env, repo, "la-doctor", "--require-config")
    assert doctor.returncode == 0, doctor.stdout + doctor.stderr
    listed = _run(env, repo, "openspec", "list", "--store", store_id)
    assert listed.returncode == 0, listed.stdout + listed.stderr
    assert _listing(repo) == before
    assert _run(env, repo, "git", "status", "--porcelain", "--ignored").stdout == ""


def test_a_deleted_store_is_reported(env: dict[str, str], repo: Path) -> None:
    _, path = _set_up_store(env, repo)
    shutil.rmtree(path)
    doctor = _run(env, repo, "la-doctor", "--require-config")
    assert doctor.returncode == 1, doctor.stdout + doctor.stderr
    assert "/la:openspec-init" in doctor.stdout


def test_the_cli_refuses_the_old_location(env: dict[str, str], repo: Path) -> None:
    old = repo / ".git" / "living-architecture" / "openspec"
    proc = _run(env, repo, "openspec", "store", "setup", _value(env, repo, "openspec_store"), "--path", str(old), "--init-git")
    assert proc.returncode != 0, proc.stdout + proc.stderr
