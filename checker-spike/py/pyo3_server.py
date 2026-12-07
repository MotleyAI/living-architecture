"""`trmv.lang.LanguageServer`'s interface over a core's PyO3 module (`checker_spike_<checker>.Core`)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from trmv.lang import Diagnostic, ExportRequest, OccurrenceIndex, Span


class PyO3LanguageServer:
    """A core loaded in-process, answering exactly as `SidecarLanguageServer` does for the same requests."""

    def __init__(self, workspace: Path, *, checker: str, read: Callable[[Path], str] | None = None) -> None:
        raise NotImplementedError

    @property
    def info(self) -> dict[str, Any]:
        raise NotImplementedError

    def __enter__(self) -> Self:
        raise NotImplementedError

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        raise NotImplementedError

    def open(self, path: Path, text: str) -> None:
        raise NotImplementedError

    def change(self, path: Path, text: str) -> None:
        raise NotImplementedError

    def definition(self, path: Path, offset: int) -> list[Span]:
        raise NotImplementedError

    def diagnostics(self, path: Path) -> list[Diagnostic]:
        raise NotImplementedError

    def export(self, request: ExportRequest) -> OccurrenceIndex:
        raise NotImplementedError
