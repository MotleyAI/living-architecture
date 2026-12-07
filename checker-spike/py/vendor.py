"""Vendors each core's checker at its pin with the spike's patch applied (design decision 23): a shallow checkout of
the pinned commit under `rust/<core>/vendor/<repo>`, `patches/<core>.patch` applied on top. Prints one JSON report;
exits 0 iff every checkout is the pin with exactly the patch applied.

Usage: vendor.py [CORE ...]   (default: every core)
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from corpus import CORES, RUST, SPIKE
from pydantic import BaseModel

PATCHES = SPIKE / "patches"


class Pin(BaseModel):
    url: str
    commit: str
    repo: str


PINS = {
    "ty": Pin(url="https://github.com/astral-sh/ruff", commit="dee82f0345a07ce404484ef0ef329e0c20c3c321", repo="ruff"),
    "pyrefly": Pin(url="https://github.com/facebook/pyrefly", commit="0fab2def9d98eb5dd94cb9ae4efef59d3857024a",
                   repo="pyrefly"),
}


def checkout(core: str) -> Path:
    return RUST / core / "vendor" / PINS[core].repo


def _git(where: Path, *args: str, check: bool = True) -> str:
    return subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True, check=check).stdout


def vendor(core: str) -> dict[str, object]:
    """`core`'s checkout at its pin, reset to the pin and the patch applied afresh."""
    pin, where = PINS[core], checkout(core)
    if not (where / ".git").is_dir():
        where.mkdir(parents=True, exist_ok=True)
        _git(where, "init", "-q")
        _git(where, "remote", "add", "origin", pin.url)
    if _git(where, "rev-parse", "-q", "--verify", f"{pin.commit}^{{commit}}", check=False).strip() != pin.commit:
        _git(where, "fetch", "-q", "--depth", "1", "origin", pin.commit)
    _git(where, "checkout", "-q", "--force", pin.commit)
    _git(where, "clean", "-q", "-fd")
    patch = PATCHES / f"{core}.patch"
    if patch.read_text(encoding="utf-8"):
        _git(where, "apply", str(patch))
    return status(core)


def status(core: str) -> dict[str, object]:
    """The checkout's commit and whether its working-tree diff is exactly the patch."""
    pin, where = PINS[core], checkout(core)
    head = _git(where, "rev-parse", "HEAD", check=False).strip()
    diff = _git(where, "diff", check=False)
    patch = (PATCHES / f"{core}.patch").read_text(encoding="utf-8")
    return {"core": core, "checkout": str(where), "commit": head, "pin": pin.commit,
            "patched": diff == patch, "ok": head == pin.commit and diff == patch}


def main(argv: list[str] | None = None) -> int:
    cores = (argv if argv is not None else sys.argv[1:]) or list(CORES)
    report = [vendor(core) for core in cores]
    print(json.dumps(report, indent=1))
    return 0 if all(r["ok"] for r in report) else 1


if __name__ == "__main__":
    sys.exit(main())
