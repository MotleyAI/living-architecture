"""Runs one conformance case end to end under two checkers and prints where their sessions differ: per export, each
fact answer and occurrence that differs (stub-only differences left out), or with `--diagnostics`, every open, change
and diagnostics call of each session in order (the Literal probe's rounds).

Usage: trace_case.py CASE CHECKER_A CHECKER_B [--diagnostics]
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path
from typing import Any

import conformance_runner as runner
from differential_run import _case_output
from recorder import Transcript, read_transcript

Key = tuple[str, int, Any]


class Args(argparse.Namespace):
    case: str
    a: str
    b: str
    diagnostics: bool


def _short(path: str) -> str:
    return path.split("/repo/")[-1] if "/repo/" in path else path.rsplit("/", 1)[-1]


def _spans(value: Any) -> Any:
    if isinstance(value, list) and value and isinstance(value[0], dict) and "path" in value[0]:
        return [(_short(d["path"]), d["start"]) for d in value]
    return value


def facts(transcript: Transcript) -> dict[Key, dict[str, Any]]:
    """Each export's fact answers by (file, offset, kinds) and occurrences by (file, start, "occ")."""
    out: dict[Key, dict[str, Any]] = {}
    for session in transcript.sessions:
        for call in session.calls:
            if call.method != "export":
                continue
            answer = call.answer or {}
            for query, found in zip(call.args["request"]["facts"], answer.get("answers", []), strict=False):
                key = (_short(query["path"]), query["offset"], tuple(query["kinds"]))
                out[key] = {k: _spans(v) for k, v in found.items() if k not in ("path", "offset", "kinds")}
            for occurrence in answer.get("occurrences", []):
                key = (_short(occurrence["span"]["path"]), occurrence["span"]["start"], "occ")
                out[key] = {"kind": occurrence["kind"], "receiver": occurrence["receiver"],
                            "declarations": [(_short(d["span"]["path"]), d["span"]["start"])
                                             for d in occurrence["declarations"]]}
    return out


def _without_stubs(found: dict[str, Any] | None) -> dict[str, Any]:
    return {k: v for k, v in (found or {}).items()
            if not (isinstance(v, list) and any(isinstance(e, tuple) and str(e[0]).endswith(".pyi") for e in v))}


def print_diagnostics(transcript: Transcript) -> None:
    for session in transcript.sessions:
        for call in session.calls:
            if call.method in ("open", "change"):
                print(f"  {call.method} {_short(call.args['path'])}")
            elif call.method == "diagnostics":
                found = [(d["code"], d["span"]["start"], d["span"]["end"], d["severity"], d["message"][:60])
                         for d in call.answer or []]
                print(f"  diagnostics {_short(call.args['path'])} {found}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    parser.add_argument("a")
    parser.add_argument("b")
    parser.add_argument("--diagnostics", action="store_true")
    args = parser.parse_args(argv, namespace=Args())
    case_dir = runner.CORPUS / "trmv" / "cases" / args.case
    case = runner.load_case(case_dir)
    variant = runner.variants(case)[0]
    base = Path(tempfile.mkdtemp(prefix="trace-"))
    transcripts: dict[str, Transcript] = {}
    for checker in (args.a, args.b):
        output, transcript = _case_output(case_dir, variant, base / checker, checker)
        transcripts[checker] = read_transcript(transcript)
        print(f"{checker}: exit {output.exit}")
        if args.diagnostics:
            print_diagnostics(transcripts[checker])
    if args.diagnostics:
        return 0
    fa, fb = facts(transcripts[args.a]), facts(transcripts[args.b])
    for key in sorted(set(fa) | set(fb), key=str):
        if _without_stubs(fa.get(key)) != _without_stubs(fb.get(key)):
            print(key)
            print(f"    {args.a}: {fa.get(key)}")
            print(f"    {args.b}: {fb.get(key)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
