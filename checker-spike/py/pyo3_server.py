"""`trmv.lang.LanguageServer`'s interface over a core's PyO3 module (`checker_spike_<checker>.Core`)."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from protocol import ProtocolServer


class PyO3LanguageServer(ProtocolServer):
    """A core loaded in-process, answering exactly as `SidecarLanguageServer` does for the same requests."""

    def __init__(self, workspace: Path, *, checker: str, read: Callable[[Path], str] | None = None) -> None:
        super().__init__(workspace, read=read)
        self.checker = checker
        self._core: Any = None

    def _start(self) -> None:
        try:
            self._module = importlib.import_module(f"checker_spike_{self.checker}")
        except ImportError as exc:
            raise self._fail(str(exc), "start") from None

    def _stop(self) -> None:
        self._core = None

    def _call(self, method: str, params: dict[str, Any]) -> Any:
        try:
            if method == "initialize":
                self._core = self._module.Core(params["workspace"])
                return self._core.info
            if self._core is None:
                raise self._fail("not running", "other")
            answer = self._core.call(method, params)
            self.core_seconds = float(self._core.core_seconds)
            return answer
        except RuntimeError as exc:
            raise self._fail(str(exc), "error") from None
