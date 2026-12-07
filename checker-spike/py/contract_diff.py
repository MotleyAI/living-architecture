"""One checker's answers on the contract fixture against the contract tests' expectations: every occurrence that
differs, then with `--facts` each query's answer and each followed fact (for debugging a core).

Usage: PYTHONPATH=tests contract_diff.py CHECKER [--facts]   (from checker-spike/)
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

from conftest import read, server_factory
from contract_cases import FILES, MEMBERS, NAMES, OCCURRENCES, QUERIES, offset
from corpus import FIXTURES
from trmv.lang import ExportRequest, FactQuery, Span


class Args(argparse.Namespace):
    checker: str
    facts: bool


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checker")
    parser.add_argument("--facts", action="store_true")
    args = parser.parse_args(argv, namespace=Args())
    root = Path(tempfile.mkdtemp(prefix="contract-")) / "contract root ü"
    shutil.copytree(FIXTURES / "contract", root)
    queries = [FactQuery(path=root / rel, offset=offset(root, rel, needle, shift), kinds=kinds)
               for _, rel, needle, shift, kinds in QUERIES]
    with server_factory(args.checker)(root) as server:
        for rel in FILES:
            server.open(root / rel, read(root / rel))
        index = server.export(ExportRequest(names=NAMES, files=[root / rel for rel in FILES], facts=queries,
                                            members=MEMBERS))

    def start(s: Span) -> tuple[str, int]:
        return (s.path.relative_to(root).as_posix() if s.path.is_relative_to(root) else s.path.name, s.start)

    def span(s: Span) -> tuple[str, int, int]:
        return (*start(s), s.end)

    got = {(*span(o.span), o.name, o.kind, tuple(start(d.span) for d in o.declarations),
            tuple(span(b) for b in o.bindings), o.receiver) for o in index.occurrences}
    by_key_got, by_key_expected = {k[:3]: k for k in got}, {k[:3]: k for k in OCCURRENCES}
    for key in sorted(set(by_key_got) | set(by_key_expected)):
        if by_key_got.get(key) != by_key_expected.get(key):
            print(f"got      {by_key_got.get(key)}\nexpected {by_key_expected.get(key)}\n")
    if args.facts:
        for (label, *_), a in zip(QUERIES, index.answers, strict=True):
            print(label, [span(s) for s in a.definition], [span(s) for s in a.type_definition], a.verdict, a.access,
                  [span(s) for s in a.ancestors], a.members, a.signature, a.callee)
        for f in index.followed:
            print("followed", f.path.name, f.offset, [start(s) for s in f.definition])
    return 0


if __name__ == "__main__":
    sys.exit(main())
