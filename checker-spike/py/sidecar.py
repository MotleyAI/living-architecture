"""`trmv.lang.LanguageServer`'s interface over a core's sidecar binary (the protocol of `rust/contract`)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from corpus import RUST
from trmv.lang import Diagnostic, ExportRequest, OccurrenceIndex, Span


def sidecar_command(checker: str) -> list[str]:
    """The release sidecar binary of `checker`'s core."""
    return [str(RUST / checker / "target" / "release" / f"checker-spike-{checker}")]


class SidecarLanguageServer:
    """A core's sidecar session over `workspace`, answering as `trmv.lang.LanguageServer` does: same methods, spans,
    errors (`LanguageServerError` kinds `start`, `exit`, `error`, `other`, its stderr and exit code filled in when the
    session stops). `checker` defaults to `CHECKER_SPIKE`; `command` replaces the sidecar binary."""

    def __init__(
        self,
        workspace: Path,
        *,
        checker: str | None = None,
        command: list[str] | None = None,
        read: Callable[[Path], str] | None = None,
    ) -> None:
        raise NotImplementedError

    @property
    def info(self) -> dict[str, Any]:
        """The core's `initialize` answer: `checker`, `version`, `revision`."""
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
