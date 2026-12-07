"""A refactor's changes rendered as the printed diff: each edit's unified diff and each move's rename lines."""

from __future__ import annotations

from pathlib import Path

import pytest

from trmv.refactor.diff_render import edit_description, move_description

# Each vector: the file's text as read, as written, and its diff's hunks.
EDITS: dict[str, tuple[str, str, str]] = {
    "lf": ("def foo() -> int:\n    return 1\n", "def bar() -> int:\n    return 1\n",
           "@@ -1,2 +1,2 @@\n-def foo() -> int:\n+def bar() -> int:\n     return 1\n"),
    "no-final-newline": ("x = 1\nfoo()", "x = 1\nbar()", "@@ -1,2 +1,2 @@\n x = 1\n-foo()+bar()"),
    "final-newline-added": ("foo()", "bar()\n", "@@ -1 +1 @@\n-foo()+bar()\n"),
    "empty-file": ("", "bar = 1\n", "@@ -0,0 +1 @@\n+bar = 1\n"),
    "emptied": ("foo = 1\n", "", "@@ -1 +0,0 @@\n-foo = 1\n"),
    "crlf": ("x = 1\r\nfoo()\r\n", "x = 1\r\nbar()\r\n", "@@ -1,2 +1,2 @@\n x = 1\n-foo()\n+bar()\n"),
    "lone-cr": ("x = 1\rfoo()\r", "x = 1\rbar()\r", "@@ -1,2 +1,2 @@\n x = 1\n-foo()\n+bar()\n"),
    "mixed": ("x = 1\r\nfoo()\ny = 2\r", "x = 1\r\nbar()\ny = 2\r", "@@ -1,3 +1,3 @@\n x = 1\n-foo()\n+bar()\n y = 2\n"),
    "non-ascii": ('s = "é😀"\nfoo()\n', 's = "é😀"\nbar()\n', '@@ -1,2 +1,2 @@\n s = "é😀"\n-foo()\n+bar()\n'),
    "many-hunks": (
        "".join(f"line{i} = foo\n" if i in (2, 40) else f"line{i} = {i}\n" for i in range(60)),
        "".join(f"line{i} = bar\n" if i in (2, 40) else f"line{i} = {i}\n" for i in range(60)),
        ("@@ -1,6 +1,6 @@\n line0 = 0\n line1 = 1\n-line2 = foo\n+line2 = bar\n line3 = 3\n line4 = 4\n line5 = 5\n"
         "@@ -38,7 +38,7 @@\n line37 = 37\n line38 = 38\n line39 = 39\n-line40 = foo\n+line40 = bar\n line41 = 41\n"
         " line42 = 42\n line43 = 43\n"),
    ),
}
PATHS = ["pkg/a.py", "pkg/é😀/módulo.py", "a b/c.py"]


@pytest.mark.parametrize("rel", PATHS)
@pytest.mark.parametrize("vector", sorted(EDITS))
def test_an_edit_renders_as_a_unified_diff(vector: str, rel: str) -> None:
    old, new, hunks = EDITS[vector]
    assert edit_description(rel, old, new) == f"--- a/{rel}\n+++ b/{rel}\n{hunks}"


@pytest.mark.parametrize("rel", PATHS)
def test_a_move_renders_as_rename_lines(rel: str) -> None:
    dest = Path(rel).with_name("moved.py").as_posix()
    assert move_description(rel, dest) == f"rename from {rel}\nrename to {dest}"
