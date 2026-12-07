"""Identical-request replay: each recorded session's calls, in order, sent to another language server, its answers
diffed against the recorded ones field by field."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, cast

from pydantic import BaseModel
from recorder import Call, LanguageServerLike, Transcript, dump_diagnostics, dump_index, dump_spans
from trmv.lang import ExportRequest, LanguageServerError

MISSING = "<missing>"
ERROR_FIELD = "<error>"


class FieldDiff(BaseModel):
    """One differing field of one call's answer. `field` is a path into the answer's JSON (`occurrences[3].span.start`,
    `[0].path`); an element or key only one side has is one diff at its own path, the other side `MISSING`; a request
    that raised differs at `ERROR_FIELD`, as `"<kind>: <message>"`."""

    session: int
    call: int
    method: str
    field: str
    recorded: Any
    replayed: Any


class ReplayReport(BaseModel):
    """How many calls were replayed, the methods in replay order, and every differing field."""

    calls: int
    order: list[str]
    diffs: list[FieldDiff]


def field_diffs(recorded: Any, replayed: Any, at: str = "") -> Iterator[tuple[str, Any, Any]]:
    """Each `(path, recorded, replayed)` where two JSON values differ, descending into lists and objects."""
    if isinstance(recorded, dict) and isinstance(replayed, dict):
        a, b = cast(dict[str, Any], recorded), cast(dict[str, Any], replayed)
        for key in [*a, *(k for k in b if k not in a)]:
            path = f"{at}.{key}" if at else key
            if key not in b:
                yield path, a[key], MISSING
            elif key not in a:
                yield path, MISSING, b[key]
            else:
                yield from field_diffs(a[key], b[key], path)
    elif isinstance(recorded, list) and isinstance(replayed, list):
        a_list, b_list = cast(list[Any], recorded), cast(list[Any], replayed)
        for i in range(max(len(a_list), len(b_list))):
            path = f"{at}[{i}]"
            if i >= len(b_list):
                yield path, a_list[i], MISSING
            elif i >= len(a_list):
                yield path, MISSING, b_list[i]
            else:
                yield from field_diffs(a_list[i], b_list[i], path)
    elif recorded != replayed:
        yield at, recorded, replayed


def _run(server: LanguageServerLike, call: Call) -> Any:
    args = call.args
    match call.method:
        case "open":
            return server.open(Path(args["path"]), args["text"])
        case "change":
            return server.change(Path(args["path"]), args["text"])
        case "definition":
            return dump_spans(server.definition(Path(args["path"]), int(args["offset"])))
        case "diagnostics":
            return dump_diagnostics(server.diagnostics(Path(args["path"])))
        case "export":
            return dump_index(server.export(ExportRequest.model_validate(args["request"])))


def replay(transcript: Transcript, factory: Callable[[Path], LanguageServerLike]) -> ReplayReport:
    """Each session of `transcript` replayed on `factory(workspace)`, entered as a context manager."""
    order: list[str] = []
    diffs: list[FieldDiff] = []
    for number, session in enumerate(transcript.sessions):
        with factory(Path(session.workspace)) as server:
            for index, call in enumerate(session.calls):
                order.append(call.method)
                recorded_error = f"{call.error.kind}: {call.error.message}" if call.error else None
                try:
                    answer = _run(server, call)
                except LanguageServerError as exc:
                    replayed_error = f"{exc.kind}: {exc.error}"
                    if replayed_error != recorded_error:
                        diffs.append(FieldDiff(session=number, call=index, method=call.method, field=ERROR_FIELD,
                                               recorded=recorded_error, replayed=replayed_error))
                    continue
                if recorded_error is not None:
                    diffs.append(FieldDiff(session=number, call=index, method=call.method, field=ERROR_FIELD,
                                           recorded=recorded_error, replayed=None))
                    continue
                diffs += [FieldDiff(session=number, call=index, method=call.method, field=path, recorded=a, replayed=b)
                          for path, a, b in field_diffs(call.answer, answer)]
    return ReplayReport(calls=len(order), order=order, diffs=diffs)
