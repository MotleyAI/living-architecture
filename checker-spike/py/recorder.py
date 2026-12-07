"""Session transcripts: every request a language server answers, in order, with its answer and the run's
environment. On disk, one JSON object per line: `{"kind": "session", ...}` when a session starts, `{"kind": "call",
"session": N, ...}` per request, `{"kind": "opened", "session": N, ...}` when it stops."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from types import TracebackType
from typing import Any, Literal, Protocol, Self

from corpus import REPO
from pydantic import BaseModel, TypeAdapter
from trmv.lang.language_server import Diagnostic, ExportRequest, LanguageServerError, OccurrenceIndex, Span

Method = Literal["open", "change", "definition", "diagnostics", "export"]
CONFIG_FILES = ("pyproject.toml", "pyrightconfig.json", "ty.toml", "pyrefly.toml", "living-architecture.yaml", "trmv.yaml")
_LOCK = threading.Lock()
_SPANS = TypeAdapter(list[Span])
_DIAGNOSTICS = TypeAdapter(list[Diagnostic])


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
    seconds: float | None = None
    server_seconds: float | None = None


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


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _repo_revision() -> str:
    done = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=False)
    return done.stdout.strip()


def environment(workspace: Path, checker: str, settings: dict[str, Any] | None = None,
                info: Mapping[str, Any] | None = None) -> Environment:
    """This process's interpreter and `sys.path`; the sha256 of each of `CONFIG_FILES` in `workspace`; the versions of
    trmv and `checker`; the revisions of this repo and, for a core, the checker's (from its `info`)."""
    configs = {name: _sha256((workspace / name).read_bytes()) for name in CONFIG_FILES if (workspace / name).is_file()}
    versions = {"trmv": importlib.metadata.version("type-rename-move")}
    revisions = {"repo": _repo_revision()}
    if checker == "basedpyright":
        versions[checker] = importlib.metadata.version("basedpyright")
    elif info is not None:
        versions[checker] = str(info.get("version", ""))
        revisions[checker] = str(info.get("revision", ""))
    return Environment(interpreter=sys.executable, sys_path=list(sys.path), configs=configs, checker=checker,
                       settings=settings or {}, versions=versions, revisions=revisions)


class Writer:
    """Appends one session's lines to a transcript file."""

    def __init__(self, transcript: Path) -> None:
        self.transcript = transcript
        self.session = -1
        self._texts: dict[str, str] = {}
        self.server_seconds = 0.0
        """Time spent waiting on the server's answers, when the wrapped class reports it (basedpyright's requests)."""

    def _append(self, record: dict[str, Any]) -> None:
        with _LOCK, open(self.transcript, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")

    def start(self, workspace: Path, env: Environment) -> None:
        with _LOCK:
            self.transcript.parent.mkdir(parents=True, exist_ok=True)
            lines = self.transcript.read_text(encoding="utf-8").splitlines() if self.transcript.exists() else []
            self.session = sum(json.loads(line)["kind"] == "session" for line in lines)
        self._append({"kind": "session", "session": self.session, "workspace": str(workspace),
                      "environment": env.model_dump(mode="json")})

    def call(self, method: Method, args: dict[str, Any], run: Callable[[], Any], dump: Callable[[Any], Any]) -> Any:
        if method in ("open", "change"):
            self._texts[args["path"]] = args["text"]
        started, self.server_seconds = time.perf_counter(), 0.0
        try:
            answer = run()
        except LanguageServerError as exc:
            error = CallError(kind=exc.kind, message=exc.error)
            seconds = round(time.perf_counter() - started, 4)
            self._append({"kind": "call", "session": self.session,
                          **Call(method=method, args=args, error=error, seconds=seconds).model_dump(mode="json")})
            raise
        seconds = round(time.perf_counter() - started, 4)
        self._append({"kind": "call", "session": self.session,
                      **Call(method=method, args=args, answer=dump(answer), seconds=seconds,
                                server_seconds=round(self.server_seconds, 4) or None).model_dump(mode="json")})
        return answer

    def stop(self) -> None:
        if self.session >= 0:
            opened = {path: _sha256(text.encode(errors="surrogateescape")) for path, text in self._texts.items()}
            self._append({"kind": "opened", "session": self.session, "opened": opened})


def dump_spans(spans: list[Span]) -> Any:
    return _SPANS.dump_python(spans, mode="json")


def dump_diagnostics(diagnostics: list[Diagnostic]) -> Any:
    return _DIAGNOSTICS.dump_python(diagnostics, mode="json")


def dump_index(index: OccurrenceIndex) -> Any:
    return index.model_dump(mode="json")


def _none(_: Any) -> None:
    return None


class RecordingLanguageServer:
    """`inner` with every call appended to `transcript` as it is answered or fails."""

    def __init__(self, inner: LanguageServerLike, transcript: Path, *, checker: str, workspace: Path) -> None:
        self.inner = inner
        self.checker = checker
        self.workspace = workspace
        self._writer = Writer(transcript)

    def __enter__(self) -> Self:
        self.inner.__enter__()
        info = getattr(self.inner, "info", None)
        self._writer.start(self.workspace, environment(self.workspace, self.checker, info=info))
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        try:
            self.inner.__exit__(exc_type, exc, tb)
        finally:
            self._writer.stop()

    def open(self, path: Path, text: str) -> None:
        self._writer.call("open", {"path": str(path), "text": text}, lambda: self.inner.open(path, text), _none)

    def change(self, path: Path, text: str) -> None:
        self._writer.call("change", {"path": str(path), "text": text}, lambda: self.inner.change(path, text), _none)

    def definition(self, path: Path, offset: int) -> list[Span]:
        return self._writer.call("definition", {"path": str(path), "offset": offset},
                                 lambda: self.inner.definition(path, offset), dump_spans)

    def diagnostics(self, path: Path) -> list[Diagnostic]:
        return self._writer.call("diagnostics", {"path": str(path)}, lambda: self.inner.diagnostics(path),
                                 dump_diagnostics)

    def export(self, request: ExportRequest) -> OccurrenceIndex:
        return self._writer.call("export", {"request": request.model_dump(mode="json")},
                                 lambda: self.inner.export(request), dump_index)


def read_transcript(path: Path) -> Transcript:
    """The sessions `path` holds, in the order they started; a missing file holds none."""
    if not path.exists():
        return Transcript()
    sessions: dict[int, Session] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        kind, number = record.pop("kind"), record.pop("session")
        if kind == "session":
            sessions[number] = Session(workspace=record["workspace"],
                                       environment=Environment.model_validate(record["environment"]))
        elif kind == "call":
            sessions[number].calls.append(Call.model_validate(record))
        else:
            sessions[number].opened = record["opened"]
    return Transcript(sessions=[sessions[n] for n in sorted(sessions)])
