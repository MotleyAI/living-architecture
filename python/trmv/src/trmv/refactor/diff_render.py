"""A refactor's changes as printed: a file's edit as a unified diff, a move as one line."""

from __future__ import annotations

import difflib

from trmv.contract import message


def _shown(text: str) -> str:
    """`text` with every line ending as `\\n`."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def edit_description(rel: str, old: str, new: str) -> str:
    """The unified diff of file `rel` from `old` to `new` (texts as read and as written)."""
    lines = difflib.unified_diff(_shown(old).splitlines(True), _shown(new).splitlines(True), "a/" + rel, "b/" + rel)
    return "".join(lines)


def move_description(rel: str, dest: str) -> str:
    return message("refactor.moved", old=rel, new=dest)
