"""The classes the import hook binds in place of `trmv.lang.language_server.LanguageServer`, imported only once that
module has executed (importing `trmv.lang` here first would run it before the hook is installed)."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from types import ModuleType, TracebackType
from typing import Any

from checker_spike_hook import CHECKER_ENV, MARKER_ENV, RECORD_ENV
from recorder import Writer, dump_diagnostics, dump_index, dump_spans, environment
from sidecar import SidecarLanguageServer


def instrumented(base: type[Any], checker: str, marker: Path | None, record: Path | None) -> type[Any]:
    """`base` logging each instantiation to `marker` and recording each session to `record`; a request a method
    makes of another (an `open` that changes) is recorded once, as the outer one."""
    impl = f"{base.__module__}.{base.__qualname__}"

    def _none(_: Any) -> None:
        return None

    class Instrumented(base):  # type: ignore[misc, valid-type]
        def __init__(self, workspace: Path, *args: Any, **kwargs: Any) -> None:
            super().__init__(workspace, *args, **kwargs)
            self._spike_workspace = workspace
            self._spike_writer: Writer | None = None
            self._spike_depth = 0
            if marker is not None:
                with open(marker, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"checker": checker, "impl": impl, "pid": os.getpid()}) + "\n")

        def __enter__(self) -> Any:
            super().__enter__()
            if record is not None:
                self._spike_writer = Writer(record)
                info = getattr(self, "info", None)
                self._spike_writer.start(self._spike_workspace, environment(self._spike_workspace, checker, info=info))
            return self

        def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None,
                     tb: TracebackType | None) -> None:
            try:
                super().__exit__(exc_type, exc, tb)
            finally:
                if self._spike_writer is not None:
                    self._spike_writer.stop()

        def _timed(self, call: Any, method: str, params: Any) -> Any:
            started = time.perf_counter()
            try:
                return call(method, params)
            finally:
                if getattr(self, "_spike_writer", None) is not None:
                    self._spike_writer.server_seconds += time.perf_counter() - started

        def _request(self, method: str, params: Any) -> Any:
            """basedpyright's round trip, timed."""
            return self._timed(super()._request, method, params)

        def _call(self, method: str, params: Any) -> Any:
            """A core's round trip, timed."""
            return self._timed(super()._call, method, params)

        def _spike(self, method: Any, args: dict[str, Any], run: Any, dump: Any) -> Any:
            if self._spike_writer is None or self._spike_depth:
                return run()
            self._spike_depth += 1
            try:
                return self._spike_writer.call(method, args, run, dump)
            finally:
                self._spike_depth -= 1

        def open(self, path: Path, text: str) -> None:
            self._spike("open", {"path": str(path), "text": text}, lambda: super(Instrumented, self).open(path, text),
                        _none)

        def change(self, path: Path, text: str) -> None:
            self._spike("change", {"path": str(path), "text": text},
                        lambda: super(Instrumented, self).change(path, text), _none)

        def definition(self, path: Path, offset: int) -> Any:
            return self._spike("definition", {"path": str(path), "offset": offset},
                               lambda: super(Instrumented, self).definition(path, offset), dump_spans)

        def diagnostics(self, path: Path) -> Any:
            return self._spike("diagnostics", {"path": str(path)},
                               lambda: super(Instrumented, self).diagnostics(path), dump_diagnostics)

        def export(self, request: Any) -> Any:
            return self._spike("export", {"request": request.model_dump(mode="json")},
                               lambda: super(Instrumented, self).export(request), dump_index)

    Instrumented.__name__ = base.__name__
    Instrumented.__qualname__ = base.__qualname__
    Instrumented.__module__ = base.__module__
    return Instrumented


def replacement(module: ModuleType) -> type[Any]:
    checker = os.environ.get(CHECKER_ENV) or "basedpyright"
    if checker == "basedpyright":
        cls: type[Any] = module.LanguageServer
    else:
        cls = SidecarLanguageServer
    marker, record = os.environ.get(MARKER_ENV), os.environ.get(RECORD_ENV)
    if marker or record:
        cls = instrumented(cls, checker, Path(marker) if marker else None, Path(record) if record else None)
    return cls
