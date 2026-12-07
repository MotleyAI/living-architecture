"""Keyword declarations through types (design decision 23): an inherited dataclass field, an inherited `__init__`
parameter, a `**kwargs` target, a later overload and `__call__`. Expected spans written by hand on
`fixtures/keywords`: each keyword's declaration is the parameter it binds, the field it fills, or the function whose
`**kwargs` takes it, as basedpyright defines one."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from conftest import read, server_factory
from corpus import FIXTURES
from trmv.lang import ExportRequest

DEFS, CALLS = "pkg/defs.py", "pkg/calls.py"
# keyword start in calls.py -> (its name, the declaration's start in defs.py)
EXPECTED = {65: ("field", 91), 74: ("name", 138), 95: ("tag", 200), 118: ("delta", 279), 141: ("kind", 419),
            164: ("depth", 569), 192: ("depth", 569)}


@pytest.fixture(scope="module")
def keywords_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("keywords") / "keywords"
    shutil.copytree(FIXTURES / "keywords", root)
    return root.resolve()


def test_pyrefly_keyword_declarations_follow_the_callee_s_types(keywords_root: Path) -> None:
    root = keywords_root
    with server_factory("pyrefly")(root) as server:
        for rel in (DEFS, CALLS):
            server.open(root / rel, read(root / rel))
        index = server.export(ExportRequest(names=sorted({n for n, _ in EXPECTED.values()}), files=[root / CALLS]))
    found = {o.span.start: (o.name, [(d.span.path.relative_to(root).as_posix(), d.span.start) for d in o.declarations])
             for o in index.occurrences if o.kind == "keyword"}
    assert found == {start: (name, [(DEFS, at)]) for start, (name, at) in EXPECTED.items()}
