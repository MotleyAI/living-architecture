"""Each core's workspace resolves its checker at the pinned revision, from its committed `Cargo.lock`."""

from __future__ import annotations

import json
import subprocess

import pytest
from corpus import RUST

PINS = {
    "ty": ({"ruff_db", "ty_ide", "ty_project", "ty_python_semantic"},
           ("git+https://github.com/astral-sh/ruff?rev=dee82f0345a07ce404484ef0ef329e0c20c3c321"
            "#dee82f0345a07ce404484ef0ef329e0c20c3c321")),
    "pyrefly": ({"pyrefly", "pyrefly_python", "pyrefly_types"},
                "git+https://github.com/facebook/pyrefly?tag=1.5.2#0fab2def9d98eb5dd94cb9ae4efef59d3857024a"),
}


@pytest.mark.parametrize("core", PINS)
def test_the_checker_crates_resolve_to_the_pin(core: str) -> None:
    done = subprocess.run(["cargo", "metadata", "--format-version", "1", "--locked"], cwd=RUST / core,
                          capture_output=True, text=True, check=True)
    names, source = PINS[core]
    found = {p["name"]: p["source"] for p in json.loads(done.stdout)["packages"] if p["name"] in names}
    assert found == dict.fromkeys(names, source)


@pytest.mark.parametrize("core", PINS)
def test_one_toolchain_pins_both_workspaces(core: str) -> None:
    done = subprocess.run(["rustc", "--version"], cwd=RUST / core, capture_output=True, text=True, check=True)
    assert done.stdout.startswith("rustc 1.100.0 ")
