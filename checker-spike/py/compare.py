"""Command outputs split into separately normalized fields, and the differences between two of them; the canonical
form of an occurrence index."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel
from trmv.lang import Diagnostic, OccurrenceIndex

Field = Literal["exit", "edits", "files", "findings", "diagnostics"]
DifferenceKind = Literal["resolution", "checker-text"]
ROOT = "<ROOT>"


class CommandOutput(BaseModel):
    """One command run under `root`: exit code, streams, the files it wrote (relative path to text) and the checker
    diagnostics its session answered."""

    root: str
    exit: int
    stdout: str
    stderr: str
    files: dict[str, str] = {}
    diagnostics: list[Diagnostic] = []


class NormalDiagnostic(BaseModel):
    path: str
    start: int
    end: int
    severity: int
    code: str
    message: str


class NormalizedOutput(BaseModel):
    """`root` written `ROOT` everywhere and `timing:` lines dropped. `edits`: each unified-diff block of stdout by its
    file; `findings`: every other non-blank line of stdout, then of stderr, in order; `diagnostics` in answer order."""

    exit: int
    edits: dict[str, str]
    files: dict[str, str]
    findings: list[str]
    diagnostics: list[NormalDiagnostic]


class Difference(BaseModel):
    """One field that differs (`key`: the file, for `edits` and `files`). Diagnostics that differ only in code,
    message or order are `checker-text`; every other difference is `resolution`."""

    field: Field
    kind: DifferenceKind
    key: str | None = None
    a: object = None
    b: object = None


def normalize(output: CommandOutput) -> NormalizedOutput:
    raise NotImplementedError


def compare(a: NormalizedOutput, b: NormalizedOutput) -> list[Difference]:
    """The differences, in field order `exit`, `edits`, `files`, `findings`, `diagnostics`, files by path."""
    raise NotImplementedError


def canonical_index(index: OccurrenceIndex) -> str:
    """`index` as JSON with sorted keys, no spaces, and occurrences, answers' lists and followed facts sorted, so two
    bindings of one core compare byte for byte."""
    raise NotImplementedError
