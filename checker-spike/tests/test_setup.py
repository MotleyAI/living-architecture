"""The setup checks: the SLayer copy (with `--slayer`), the dangling-reference counts against
`results/dangling.json` and the blind-spot fixture's own tests (with `--tools`)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import check_slayer
import dangling_check
import pytest
from corpus import FIXTURES, SPIKE


def _option(config: pytest.Config, name: str) -> Path:
    value = config.getoption(name)
    if value is None:
        pytest.skip(f"needs {name}")
    return Path(value).resolve()


@pytest.mark.slayer
def test_the_slayer_copy_is_the_spike_s(pytestconfig: pytest.Config) -> None:
    assert check_slayer.main(["--slayer", str(_option(pytestconfig, "--slayer"))]) == 0


def test_the_dangling_counts_are_the_recorded_ones(pytestconfig: pytest.Config) -> None:
    report = dangling_check.check(_option(pytestconfig, "--tools"))
    assert report["ok"] is True
    assert report == json.loads((SPIKE / "results" / "dangling.json").read_text(encoding="utf-8"))


def test_the_blindspot_fixture_s_tests_pass_in_their_own_venv(pytestconfig: pytest.Config, tmp_path: Path) -> None:
    _option(pytestconfig, "--tools")
    root = tmp_path / "blindspot"
    shutil.copytree(FIXTURES / "blindspot", root)
    python = root / ".venv" / "bin" / "python"
    subprocess.run(["uv", "venv", "-q", "-p", "3.12", str(root / ".venv")], check=True)
    subprocess.run(["uv", "pip", "install", "-q", "-p", str(python), "pydantic", "pytest"], check=True)
    done = subprocess.run([str(python), "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], cwd=root,
                          capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout
    assert "4 passed" in done.stdout
