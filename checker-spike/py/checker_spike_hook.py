"""The import hook that runs the unchanged trmv on a core: as `trmv.lang.language_server` executes, its
`LanguageServer` is replaced, so every by-name import binds the replacement.

- `CHECKER_SPIKE=ty|pyrefly`: `sidecar.SidecarLanguageServer`; unset or `basedpyright`: the real class.
- `CHECKER_SPIKE_MARKER=FILE`: each instantiation appends `{"checker", "impl", "pid"}` as one JSON line.
- `CHECKER_SPIKE_RECORD=FILE`: each session is recorded there (`recorder`).
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

CHECKER_ENV = "CHECKER_SPIKE"
MARKER_ENV = "CHECKER_SPIKE_MARKER"
RECORD_ENV = "CHECKER_SPIKE_RECORD"


def install() -> None:
    """Install the hook as the environment asks; nothing when it asks for nothing."""
    raise NotImplementedError


def shim_env(
    checker: str, *, marker: Path | None = None, record: Path | None = None, base: Mapping[str, str] | None = None
) -> dict[str, str]:
    """`base` (default: this process's environment) with the shim on `PYTHONPATH` and the hook's variables set for
    `checker`; any inherited hook variable not asked for is removed."""
    raise NotImplementedError
