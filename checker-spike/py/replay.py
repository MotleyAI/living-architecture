"""Identical-request replay: each recorded session's calls, in order, sent to another language server, its answers
diffed against the recorded ones field by field."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from recorder import LanguageServerLike, Transcript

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


def replay(transcript: Transcript, factory: Callable[[Path], LanguageServerLike]) -> ReplayReport:
    """Each session of `transcript` replayed on `factory(workspace)`, entered as a context manager."""
    raise NotImplementedError
