"""Session transcripts: every request a language server answers, in order, with its answer and the run's
environment. On disk, one JSON object per line: `{"kind": "session", ...}` when a session starts, `{"kind": "call",
"session": N, ...}` per request, `{"kind": "opened", "session": N, ...}` when it stops."""

from __future__ import annotations

from pathlib import Path
from types import TracebackType
from typing import Any, Literal, Protocol, Self

from pydantic import BaseModel
from trmv.lang import Diagnostic, ExportRequest, OccurrenceIndex, Span

Method = Literal["open", "change", "definition", "diagnostics", "export"]
CONFIG_FILES = ("pyproject.toml", "pyrightconfig.json", "ty.toml", "pyrefly.toml", "living-architecture.yaml", "trmv.yaml")


class LanguageServerLike(Protocol):
    def __enter__(self) -> Self: ...
    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None: ...
    def open(self, path: Path, text: str) -> None: ...
    def change(self, path: Path, text: str) -> None: ...
    def definition(self, path: Path, offset: int) -> list[Span]: ...
    def diagnostics(self, path: Path) -> list[Diagnostic]: ...
    def export(self, request: ExportRequest) -> OccurrenceIndex: ...


class CallError(BaseModel):
    """A `LanguageServerError` a request raised."""

    kind: str
    message: str


class Call(BaseModel):
    """One request in JSON form: `args` as `{path, text}`, `{path, offset}`, `{path}` or `{request}`; the answer as
    the method's return value dumped to JSON."""

    method: Method
    args: dict[str, Any]
    answer: Any = None
    error: CallError | None = None


class Environment(BaseModel):
    """What a session's answers depend on besides its requests."""

    interpreter: str
    sys_path: list[str]
    configs: dict[str, str]
    checker: str
    settings: dict[str, Any] = {}
    versions: dict[str, str]
    revisions: dict[str, str]


class Session(BaseModel):
    """One language server session: its calls in order and, by path, the sha256 of each opened file's last text."""

    workspace: str
    environment: Environment
    calls: list[Call] = []
    opened: dict[str, str] = {}


class Transcript(BaseModel):
    sessions: list[Session] = []


def environment(workspace: Path, checker: str, settings: dict[str, Any] | None = None) -> Environment:
    """This process's interpreter and `sys.path`; the sha256 of each of `CONFIG_FILES` in `workspace`; the versions of
    trmv and `checker`; the revisions of this repo and, for a core, the checker's."""
    raise NotImplementedError


class RecordingLanguageServer:
    """`inner` with every call appended to `transcript` as it is answered or fails."""

    def __init__(self, inner: LanguageServerLike, transcript: Path, *, checker: str, workspace: Path) -> None:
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


def read_transcript(path: Path) -> Transcript:
    """The sessions `path` holds, in the order they started; a missing file holds none."""
    raise NotImplementedError
