"""`trmv.lang.LanguageServer`'s interface over the sidecar protocol of `rust/contract`, whatever carries it: paths,
UTF-16 positions, versions and the answers' conversion to trmv's models, the same for every binding."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import TracebackType
from typing import Any, Literal, Self, cast

from trmv.lang.language_server import (
    FACT_KINDS,
    Declaration,
    Diagnostic,
    ExportRequest,
    FactKind,
    LanguageServerError,
    Occurrence,
    OccurrenceIndex,
    PositionFacts,
    Span,
    _line_starts,  # pyright: ignore[reportPrivateUsage]
    utf16_index,
    utf16_position,
)

ErrorKind = Literal["start", "exit", "error", "other"]


def read_text(path: Path) -> str:
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as fh:
        return fh.read()


class ProtocolServer:
    """A core session over `workspace`; subclasses carry `_call(method, params)` and start and stop the core."""

    def __init__(self, workspace: Path, *, read: Callable[[Path], str] | None = None) -> None:
        self.workspace = workspace
        self._read = read or read_text
        self._texts: dict[Path, str] = {}
        self._starts: dict[Path, list[int]] = {}
        self._versions: dict[Path, int] = {}
        self._info: dict[str, Any] = {}
        self._failure: LanguageServerError | None = None
        self.core_seconds = 0.0
        """The time the last call spent inside the core."""

    @property
    def info(self) -> dict[str, Any]:
        """The core's `initialize` answer: `checker`, `version`, `revision`."""
        return dict(self._info)

    def _start(self) -> None:
        raise NotImplementedError

    def _stop(self) -> None:
        raise NotImplementedError

    def _call(self, method: str, params: dict[str, Any]) -> Any:
        raise NotImplementedError

    def __enter__(self) -> Self:
        try:
            self._start()
            info = self._call("initialize", {"workspace": str(self.workspace)})
            if not isinstance(info, dict):
                raise self._fail("initialize", "other")
            self._info = cast(dict[str, Any], info)
        except BaseException:
            self._stop()
            raise
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self._stop()

    def _fail(self, error: str, kind: ErrorKind) -> LanguageServerError:
        """The error to raise, its stderr and exit code filled in when the session stops."""
        if self._failure is None:
            self._failure = LanguageServerError(error, kind=kind)
        return self._failure

    def _text(self, path: Path) -> str:
        if path not in self._texts:
            self._texts[path] = self._read(path)
        return self._texts[path]

    def _line_starts(self, path: Path) -> list[int]:
        if path not in self._starts:
            self._starts[path] = _line_starts(self._text(path))
        return self._starts[path]

    def _position(self, path: Path, offset: int) -> dict[str, int]:
        line, character = utf16_position(self._text(path), offset, self._line_starts(path))
        return {"line": line, "character": character}

    def _index(self, path: Path, position: dict[str, Any]) -> int:
        line, character = int(position["line"]), int(position["character"])
        return utf16_index(self._text(path), line, character, self._line_starts(path))

    def _span(self, location: dict[str, Any]) -> Span | None:
        path = Path(location["path"])
        try:
            rng = location["range"]
            return Span(path=path, start=self._index(path, rng["start"]), end=self._index(path, rng["end"]))
        except OSError:
            return None

    def _spans(self, locations: list[dict[str, Any]] | None) -> tuple[Span, ...]:
        found = (self._span(d) for d in locations or [])
        return tuple(s for s in found if s is not None)

    def _declarations(self, locations: list[dict[str, Any]] | None) -> tuple[Declaration, ...]:
        """Each declaration's span from its name on: a `*args` or `**kwargs` parameter's stars left out."""
        out: list[Declaration] = []
        for span in self._spans(locations):
            text, start = self._text(span.path), span.start
            while start < span.end and text[start] in "* \t":
                start += 1
            out.append(Declaration(span=span.model_copy(update={"start": start})))
        return tuple(out)

    def open(self, path: Path, text: str) -> None:
        """Hand the core `text` as the content of `path`; a path already open is changed to it."""
        if path in self._versions:
            if self._texts.get(path) != text:
                self.change(path, text)
            return
        self._texts[path] = text
        self._starts.pop(path, None)
        self._versions[path] = 1
        self._call("open", {"path": str(path), "text": text, "version": 1})

    def change(self, path: Path, text: str) -> None:
        self._texts[path] = text
        self._starts.pop(path, None)
        self._versions[path] = self._versions.get(path, 0) + 1
        self._call("change", {"path": str(path), "text": text, "version": self._versions[path]})

    def definition(self, path: Path, offset: int) -> list[Span]:
        found = self._call("definition", {"path": str(path), "position": self._position(path, offset)})
        if not isinstance(found, list):
            raise self._fail("definition", "error")
        return list(self._spans(cast(list[dict[str, Any]], found)))

    def diagnostics(self, path: Path) -> list[Diagnostic]:
        """The diagnostics of `path` as its current text stands."""
        found = self._call("diagnostics", {"path": str(path)})
        if not isinstance(found, list):
            raise self._fail("diagnostics", "error")
        out: list[Diagnostic] = []
        for item in cast(list[dict[str, Any]], found):
            rng = item["range"]
            span = Span(path=path, start=self._index(path, rng["start"]), end=self._index(path, rng["end"]))
            out.append(Diagnostic(span=span, code=str(item.get("code", "")), severity=int(item.get("severity", 1)),
                                  message=str(item.get("message", ""))))
        return out

    def _facts(self, item: dict[str, Any], path: Path | None = None, offset: int | None = None) -> PositionFacts:
        if path is None or offset is None:
            path = Path(item["path"])
            offset = self._index(path, item["position"])
        kinds = cast(tuple[FactKind, ...], tuple(k for k in FACT_KINDS if k in item))
        found = cast(dict[str, Any], item.get("class") or {})
        signature = cast(dict[str, Any], item.get("signature") or {})
        return PositionFacts(
            path=path, offset=offset, kinds=kinds,
            definition=self._spans(item.get("definition")),
            type_definition=self._spans(item.get("typeDefinition")),
            verdict=item.get("verdict"), access=item.get("access"),
            ancestors=self._spans(found.get("mro")), members=tuple(str(m) for m in found.get("members") or []),
            signature=tuple(tuple(str(n) for n in names) for names in signature.get("alternatives") or []),
            callee=signature.get("callee"),
        )

    def _occurrence(self, item: dict[str, Any]) -> Occurrence:
        path, name, rng = Path(item["path"]), item["name"], item["range"]
        span = Span(path=path, start=self._index(path, rng["start"]), end=self._index(path, rng["end"]))
        if self._text(path)[span.start:span.end] != name:
            raise self._fail("export", "other")
        return Occurrence(span=span, name=name, kind=item["kind"],
                          declarations=self._declarations(item.get("declarations")),
                          bindings=self._spans(item.get("bindings")), receiver=item.get("receiver"))

    def export(self, request: ExportRequest) -> OccurrenceIndex:
        """The occurrences of `request.names` in its files (opened before) and its position facts, in one request."""
        found = self._call("export", {
            "names": request.names,
            "files": [str(p) for p in request.files],
            "facts": [{"path": str(q.path), "position": self._position(q.path, q.offset), "kinds": list(q.kinds)}
                      for q in request.facts],
            "members": request.members,
        })
        if not isinstance(found, dict):
            raise self._fail("export", "error")
        result = cast(dict[str, Any], found)
        occurrences = [self._occurrence(item) for item in result.get("occurrences") or []]
        answers = [self._facts(item, q.path, q.offset)
                   for q, item in zip(request.facts, result.get("answers") or [], strict=True)]
        followed: list[PositionFacts] = []
        for item in result.get("followed") or []:
            try:
                followed.append(self._facts(item))
            except OSError:
                continue
        return OccurrenceIndex(occurrences=occurrences, answers=answers, followed=followed)
