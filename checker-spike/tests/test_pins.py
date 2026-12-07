"""Each core's workspace takes its checker by path from the vendored checkout of the pin, with exactly the spike's
patch applied (`py/vendor.py`)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import vendor
from corpus import RUST

PINS = {
    "ty": {"ruff_db", "ty_ide", "ty_project", "ty_python_semantic"},
    "pyrefly": {"pyrefly", "pyrefly_python", "pyrefly_types"},
}


@pytest.mark.parametrize("core", PINS)
def test_the_checker_crates_resolve_to_the_patched_pin(core: str) -> None:
    done = subprocess.run(["cargo", "metadata", "--format-version", "1", "--locked"], cwd=RUST / core,
                          capture_output=True, text=True, check=True)
    checkout = vendor.checkout(core).resolve()
    found = {p["name"]: p for p in json.loads(done.stdout)["packages"] if p["name"] in PINS[core]}
    assert set(found) == PINS[core]
    assert all(p["source"] is None and checkout in Path(p["manifest_path"]).resolve().parents for p in found.values())
    status = vendor.status(core)
    assert (status["commit"], status["patched"]) == (vendor.PINS[core].commit, True)


@pytest.mark.parametrize("core", PINS)
def test_one_toolchain_pins_both_workspaces(core: str) -> None:
    done = subprocess.run(["rustc", "--version"], cwd=RUST / core, capture_output=True, text=True, check=True)
    assert done.stdout.startswith("rustc 1.100.0 ")
