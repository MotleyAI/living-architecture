"""One trmv command run on one checker through the shim, recorded, with its own occurrence-index cache."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel


class RunResult(BaseModel):
    argv: list[str]
    cwd: Path
    checker: str
    cache_dir: Path
    transcript: Path
    exit: int
    stdout: str
    stderr: str


def run_command(
    argv: list[str], *, cwd: Path, checker: str, scratch: Path, cache_dir: Path | None = None
) -> RunResult:
    """`argv` (its first item a trmv command, run from this checkout's venv) in `cwd` under the shim for `checker`,
    recorded to a new transcript under `scratch`. `LA_CACHE_DIR` is `cache_dir`, else a new empty directory under
    `scratch`, never one another run used."""
    raise NotImplementedError
