"""Command outputs split into separately normalized fields, and the differences between two of them; the canonical
form of an occurrence index."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel
from trmv.lang import Diagnostic, OccurrenceIndex

Field = Literal["exit", "edits", "files", "findings", "diagnostics"]
DifferenceKind = Literal["resolution", "checker-text"]
ROOT = "<ROOT>"
FIELDS: tuple[Field, ...] = ("exit", "edits", "files", "findings", "diagnostics")
_TIMING = re.compile(r"^\s*timing:")
_DIFF_START = re.compile(r"^--- a/(.+)$")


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


def _relative(root: str, path: Path) -> str:
    text = str(path)
    return text[len(root) + 1:] if text.startswith(root + "/") else text.replace(root, ROOT)


def _split_stdout(stdout: str) -> tuple[dict[str, str], list[str]]:
    """Each unified-diff block by its file, and the other non-blank lines."""
    edits: dict[str, str] = {}
    other: list[str] = []
    current: str | None = None
    for line in stdout.splitlines():
        started = _DIFF_START.match(line)
        if started:
            current = started.group(1)
            edits[current] = line + "\n"
        elif current is not None and (line[:1] in ("+", "-", " ", "@", "\\") and line != ""):
            edits[current] += line + "\n"
        else:
            current = None
            if line.strip():
                other.append(line)
    return edits, other


def normalize(output: CommandOutput) -> NormalizedOutput:
    root = output.root
    edits, findings = _split_stdout(output.stdout.replace(root, ROOT))
    findings += [line for line in output.stderr.replace(root, ROOT).splitlines()
                 if line.strip() and not _TIMING.match(line)]
    diagnostics = [NormalDiagnostic(path=_relative(root, d.span.path), start=d.span.start, end=d.span.end,
                                    severity=d.severity, code=d.code, message=d.message) for d in output.diagnostics]
    return NormalizedOutput(exit=output.exit, edits=edits, files=dict(sorted(output.files.items())), findings=findings,
                            diagnostics=diagnostics)


def _keyed(field: Field, a: dict[str, str], b: dict[str, str]) -> list[Difference]:
    return [Difference(field=field, kind="resolution", key=key, a=a.get(key), b=b.get(key))
            for key in sorted(set(a) | set(b)) if a.get(key) != b.get(key)]


def _located(d: NormalDiagnostic) -> tuple[str, int, int, int]:
    return d.path, d.start, d.end, d.severity


def compare(a: NormalizedOutput, b: NormalizedOutput) -> list[Difference]:
    """The differences, in field order `exit`, `edits`, `files`, `findings`, `diagnostics`, files by path."""
    out: list[Difference] = []
    if a.exit != b.exit:
        out.append(Difference(field="exit", kind="resolution", a=a.exit, b=b.exit))
    out += _keyed("edits", a.edits, b.edits)
    out += _keyed("files", a.files, b.files)
    if a.findings != b.findings:
        out.append(Difference(field="findings", kind="resolution", a=a.findings, b=b.findings))
    if a.diagnostics != b.diagnostics:
        same_spans = sorted(map(_located, a.diagnostics)) == sorted(map(_located, b.diagnostics))
        out.append(Difference(field="diagnostics", kind="checker-text" if same_spans else "resolution",
                              a=[d.model_dump() for d in a.diagnostics], b=[d.model_dump() for d in b.diagnostics]))
    return out


def _sorted(items: list[Any]) -> list[Any]:
    return sorted(items, key=lambda v: json.dumps(v, sort_keys=True))


def canonical_index(index: OccurrenceIndex) -> str:
    """`index` as JSON with sorted keys, no spaces, and occurrences and followed facts sorted (answers keep request
    order, each list inside keeps the checker's), so two bindings of one core compare byte for byte."""
    data = index.model_dump(mode="json")
    data["occurrences"] = _sorted(data["occurrences"])
    data["followed"] = _sorted(data["followed"])
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
