"""The contract fixture's files, the names and facts the contract tests ask about, and offsets into it."""

from __future__ import annotations

from pathlib import Path

from conftest import read

NAMES = ["Base", "render", "label", "Kid", "models", "args", "kwargs", "size", "scale"]
FILES = ["pkg/__init__.py", "pkg/broken.py", "pkg/cr.py", "pkg/crlf.py", "pkg/models.py", "pkg/use.py", "pkg/wide.py",
         "pkg/ünï.py"]
MEMBERS = ["render", "keys", "nope"]
I, M, U, W, CR, CRLF, N = "pkg/__init__.py", "pkg/models.py", "pkg/use.py", "pkg/wide.py", "pkg/cr.py", "pkg/crlf.py", "pkg/ünï.py"
MODULE, BASE, KID_CLASS = ((M, 0),), ((M, 6),), ((M, 146),)
USE_BASE = ((U, 68, 72), (I, 23, 27))

# (file, start, end, name, kind, declaration starts, bindings, receiver)
OCCURRENCES = {
    (I, 9, 15, "models", "module", MODULE, (), None),
    (I, 23, 27, "Base", "import", BASE, ((I, 23, 27),), None),
    (I, 41, 45, "Base", "all-entry", BASE, ((I, 23, 27),), None),
    (CR, 9, 15, "models", "module", MODULE, (), None),
    (CR, 23, 27, "Base", "import", BASE, ((CR, 23, 27),), None),
    (CR, 42, 46, "Base", "name", BASE, ((CR, 23, 27),), None),
    (CR, 59, 63, "Base", "name", BASE, ((CR, 23, 27),), None),
    (CRLF, 9, 15, "models", "module", MODULE, (), None),
    (CRLF, 23, 27, "Base", "import", BASE, ((CRLF, 23, 27),), None),
    (CRLF, 47, 51, "Base", "name", BASE, ((CRLF, 23, 27),), None),
    (CRLF, 65, 69, "Base", "name", BASE, ((CRLF, 23, 27),), None),
    (M, 6, 10, "Base", "name", BASE, (), None),
    (M, 16, 20, "size", "name", ((M, 16),), (), None),
    (M, 39, 45, "render", "name", ((M, 39),), (), None),
    (M, 52, 57, "scale", "name", ((M, 52),), (), None),
    (M, 67, 72, "label", "name", ((M, 67),), (), None),
    (M, 111, 116, "scale", "name", ((M, 52),), (), None),
    (M, 124, 128, "size", "member", ((M, 16),), (), None),
    (M, 132, 137, "label", "name", ((M, 67),), (), None),
    (M, 152, 156, "Base", "name", BASE, (), None),
    (M, 167, 173, "render", "name", ((M, 167),), (), None),
    (M, 180, 185, "scale", "name", ((M, 180),), (), None),
    (M, 195, 200, "label", "name", ((M, 195),), (), None),
    (M, 293, 297, "size", "name", ((M, 293),), (), None),
    (M, 305, 309, "args", "name", ((M, 305),), (), None),
    (M, 318, 324, "kwargs", "name", ((M, 318),), (), None),
    (M, 334, 338, "Base", "name", BASE, (), None),
    (M, 351, 355, "Base", "name", BASE, (), None),
    (M, 367, 371, "size", "member", ((M, 16),), (), None),
    (M, 374, 378, "size", "name", ((M, 293),), (), None),
    (M, 385, 389, "args", "name", ((M, 305),), (), None),
    (M, 397, 403, "kwargs", "name", ((M, 318),), (), None),
    (U, 35, 41, "models", "module", MODULE, (), None),
    (U, 45, 51, "models", "alias", MODULE, (), None),
    (U, 68, 72, "Base", "import", BASE, USE_BASE, None),
    (U, 82, 88, "models", "module", MODULE, (), None),
    (U, 105, 108, "Kid", "alias", KID_CLASS, ((U, 105, 108),), None),
    (U, 124, 128, "Base", "name", BASE, USE_BASE, None),
    (U, 151, 157, "render", "member", ((M, 39),), (), None),
    (U, 161, 166, "label", "keyword", ((M, 67),), (), None),
    (U, 203, 209, "render", "member", (), (), "Unknown"),
    (U, 257, 263, "render", "member", (), (), "Any"),
    (U, 285, 289, "Base", "forward-reference", BASE, USE_BASE, None),
    (U, 313, 317, "size", "member", ((M, 16),), (), None),
    (U, 350, 353, "Kid", "name", KID_CLASS, ((U, 105, 108),), None),
    (U, 371, 377, "render", "member", ((M, 167),), (), None),
    (U, 378, 383, "scale", "keyword", ((M, 180),), (), None),
    (U, 389, 395, "models", "name", MODULE, (), None),
    (U, 415, 421, "render", "member", ((M, 39),), (), None),
    (W, 9, 15, "models", "module", MODULE, (), None),
    (W, 23, 27, "Base", "import", BASE, ((W, 23, 27),), None),
    (W, 49, 53, "Base", "name", BASE, ((W, 23, 27),), None),
    (N, 9, 15, "models", "module", MODULE, (), None),
    (N, 23, 27, "Base", "import", BASE, ((N, 23, 27),), None),
    (N, 44, 48, "Base", "name", BASE, ((N, 23, 27),), None),
    (N, 61, 65, "Base", "name", BASE, ((N, 23, 27),), None),
}
# (label, file, needle, characters into the needle, kinds)
QUERIES = [
    ("typed render", U, "render(2", 0, ("definition", "verdict", "access", "class", "signature")),
    ("typed label", U, 'label="x"', 0, ("definition", "signature")),
    ("untyped render", U, "render(3", 0, ("definition", "verdict", "access", "signature")),
    ("any render", U, "render(4", 0, ("definition", "verdict", "access", "signature")),
    ("kid", U, "kid.render", 0, ("typeDefinition", "verdict")),
    ("Kid call", U, "Kid()", 0, ("definition", "signature")),
    ("build call", U, "build(", 0, ("signature",)),
    ("Child", M, "class Child", 6, ("class",)),
    ("Bag", M, "class Bag", 6, ("class",)),
    ("scale use", M, "scale *", 0, ("definition",)),
    ("Base after astral", W, "Base()", 0, ("definition",)),
]

def offset(root: Path, rel: str, needle: str, shift: int = 0) -> int:
    return read(root / rel).index(needle) + shift
