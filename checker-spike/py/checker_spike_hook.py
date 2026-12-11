"""The import hook that runs the unchanged trmv on a core: as `trmv.lang.language_server` executes, its
`LanguageServer` is replaced, so every by-name import binds the replacement.

- `CHECKER_SPIKE=ty|pyrefly`: `sidecar.SidecarLanguageServer`; unset or `basedpyright`: the real class.
- `CHECKER_SPIKE_MARKER=FILE`: each instantiation appends `{"checker", "impl", "pid"}` as one JSON line.
- `CHECKER_SPIKE_RECORD=FILE`: each session is recorded there (`recorder`).
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.machinery
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType

CHECKER_ENV = "CHECKER_SPIKE"
MARKER_ENV = "CHECKER_SPIKE_MARKER"
RECORD_ENV = "CHECKER_SPIKE_RECORD"
TARGET = "trmv.lang.language_server"
SHIM = Path(__file__).resolve().parent / "shim"


class _Loader(importlib.abc.Loader):
    def __init__(self, inner: importlib.abc.Loader) -> None:
        self.inner = inner

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> ModuleType | None:
        return self.inner.create_module(spec)

    def exec_module(self, module: ModuleType) -> None:
        self.inner.exec_module(module)
        module.LanguageServer = importlib.import_module("shim_classes").replacement(module)


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname: str, path: Sequence[str] | None, target: ModuleType | None = None
                  ) -> importlib.machinery.ModuleSpec | None:
        if fullname != TARGET:
            return None
        spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
        if spec is not None and spec.loader is not None:
            spec.loader = _Loader(spec.loader)
        return spec


def install() -> None:
    """Install the hook as the environment asks; nothing when it asks for nothing."""
    checker = os.environ.get(CHECKER_ENV) or "basedpyright"
    if checker == "basedpyright" and not (os.environ.get(MARKER_ENV) or os.environ.get(RECORD_ENV)):
        return
    if not any(isinstance(f, _Finder) for f in sys.meta_path):
        sys.meta_path.insert(0, _Finder())


def shim_env(
    checker: str, *, marker: Path | None = None, record: Path | None = None, base: Mapping[str, str] | None = None
) -> dict[str, str]:
    """`base` (default: this process's environment) with the shim and the spike's `py/` on `PYTHONPATH` and the hook's
    variables set for `checker`; any inherited hook variable not asked for is removed."""
    env = {k: v for k, v in (os.environ if base is None else base).items()
           if k not in (CHECKER_ENV, MARKER_ENV, RECORD_ENV)}
    env["PYTHONPATH"] = os.pathsep.join([str(SHIM), str(SHIM.parent),
                                         *([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])])
    if checker != "basedpyright":
        env[CHECKER_ENV] = checker
    if marker is not None:
        env[MARKER_ENV] = str(marker)
    if record is not None:
        env[RECORD_ENV] = str(record)
    return env
