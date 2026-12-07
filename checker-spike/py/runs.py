"""One trmv command run on one checker through the shim, recorded, with its own occurrence-index cache."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from checker_spike_hook import CHECKER_ENV, MARKER_ENV, RECORD_ENV, shim_env
from corpus import TRMV_BIN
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
    scratch.mkdir(parents=True, exist_ok=True)
    if cache_dir is None:
        cache_dir = Path(tempfile.mkdtemp(prefix=f"cache-{checker}-", dir=scratch))
    handle, name = tempfile.mkstemp(prefix=f"transcript-{checker}-", suffix=".jsonl", dir=scratch)
    os.close(handle)
    transcript = Path(name)
    transcript.unlink()
    base = {k: v for k, v in os.environ.items() if k not in (CHECKER_ENV, MARKER_ENV, RECORD_ENV, "PYTHONPATH")}
    env = {**shim_env(checker, record=transcript, base=base), "LA_CACHE_DIR": str(cache_dir)}
    done = subprocess.run([str(TRMV_BIN / argv[0]), *argv[1:]], cwd=cwd, env=env, capture_output=True, text=True,
                          check=False)
    return RunResult(argv=argv, cwd=cwd, checker=checker, cache_dir=cache_dir, transcript=transcript,
                     exit=done.returncode, stdout=done.stdout, stderr=done.stderr)
