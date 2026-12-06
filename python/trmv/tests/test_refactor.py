import re
import sys
from pathlib import Path

import pytest

from project_files import file_tree, write_project
from refactor_cli import entry_refusal, readouterr, run, run_raw
from trmv.cli.trmv_refactor import trmv_refactor as main
from trmv.contract import message
from trmv.refactor import writer
from trmv.refactor.python_refactor import RefactorError, _offset_from_line_col


@pytest.fixture
def project(tmp_path: Path) -> Path:
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "a.py").write_text("def foo() -> int:\n    return 1\n\n\nclass Thing:\n    pass\n")
    (pkg / "b.py").write_text("from pkg.a import foo\n\n\ndef use() -> int:\n    return foo()\n")
    (pkg / "c.py").write_text("")
    (pkg / "sub").mkdir()
    (pkg / "sub" / "__init__.py").write_text("")
    return tmp_path


def _run(project: Path, *args: str) -> int:
    return main(["--project", str(project), *args])


def _rename_foo(project: Path, *flags: str, rel: str = "pkg/a.py") -> int:
    return _run(project, *flags, "rename", "--file", str(project / rel), "--symbol", "foo", "--new-name", "bar")


def test_offset_from_line_col() -> None:
    assert _offset_from_line_col("ab\ncd\n", 2, 2) == 4


def test_offset_line_out_of_range() -> None:
    with pytest.raises(RefactorError, match="out of range"):
        _offset_from_line_col("ab\n", 5, 1)


def test_rename_dry_run_writes_nothing(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = file_tree(project)
    assert _rename_foo(project) == 0
    assert "DRY-RUN. 2 file(s) would change" in readouterr(capsys).out
    assert file_tree(project) == before


def test_rename_apply_changes_only_the_renamed_files(project: Path) -> None:
    before = file_tree(project)
    assert _rename_foo(project, "--apply") == 0
    after = file_tree(project)
    assert sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k)) == ["pkg/a.py", "pkg/b.py"]


def test_rename_apply_rewrites_references(project: Path) -> None:
    _run(project, "--apply", "rename", "--file", str(project / "pkg" / "a.py"), "--symbol", "foo", "--new-name", "bar")
    assert "def bar()" in (project / "pkg" / "a.py").read_text()
    b = (project / "pkg" / "b.py").read_text()
    assert "from pkg.a import bar" in b
    assert "return bar()" in b


def test_rename_by_line_col(project: Path) -> None:
    _run(project, "--apply", "rename", "--file", str(project / "pkg" / "a.py"), "--line", "5", "--col", "7",
         "--new-name", "Other")
    assert "class Other:" in (project / "pkg" / "a.py").read_text()


def test_retarget_needs_a_locator(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(project, "retarget", "--file", str(project / "pkg" / "a.py"), "--target", "x") == 1
    assert "provide one of" in readouterr(capsys).err


def test_move_symbol(project: Path) -> None:
    _run(project, "--apply", "move-symbol", "--file", str(project / "pkg" / "a.py"), "--symbol", "foo",
         "--dest", str(project / "pkg" / "c.py"))
    assert "def foo()" in (project / "pkg" / "c.py").read_text()
    assert "def foo()" not in (project / "pkg" / "a.py").read_text()
    b = (project / "pkg" / "b.py").read_text()
    assert "from pkg.c import foo" in b
    assert "return foo()" in b
    assert "pkg.a" not in b


def test_move_module(project: Path) -> None:
    _run(project, "--apply", "move-module", "--module", str(project / "pkg" / "a.py"),
         "--dest", str(project / "pkg" / "sub"))
    assert (project / "pkg" / "sub" / "a.py").is_file()
    assert not (project / "pkg" / "a.py").exists()
    assert "from pkg.sub.a import foo" in (project / "pkg" / "b.py").read_text()


def test_path_outside_project(
    project: Path, tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    outside = tmp_path_factory.mktemp("elsewhere") / "x.py"
    outside.write_text("def foo():\n    pass\n")
    assert _run(project, "rename", "--file", str(outside), "--symbol", "foo", "--new-name", "bar") == 1
    assert "not inside the project" in readouterr(capsys).err


def test_rename_in_file_with_kwonly_string_default(project: Path) -> None:
    target = project / "pkg" / "k.py"
    target.write_text('def f(*, m: str = "(host)") -> str:\n    return m\n\n\ndef g() -> str:\n    return f()\n')
    _run(project, "--apply", "rename", "--file", str(target), "--symbol", "g", "--new-name", "h")
    assert "def h()" in target.read_text()


SCENARIOS = [
    pytest.param(
        "from typing import Annotated\n\n\n"
        "def Field(description: str) -> object:\n    return description\n\n\n"
        'async def probe(p: Annotated[_Payload | None, Field(description="param text")] = None) -> str:\n'
        '    """Docstring text."""\n'
        '    return ""\n',
        "Field",
        "Info",
        ["+def Info(description: str) -> object:",
         '+async def probe(p: Annotated[_Payload | None, Info(description="param text")] = None) -> str:'],
        id="annotated-parameter",
    ),
    pytest.param(
        'def g(*a: object) -> object:\n    return a\n\n\nd = 1\nc = g(f"{d}" "(")\n',
        "g",
        "h",
        ["+def h(*a: object) -> object:", '+c = h(f"{d}" "(")'],
        id="fstring-then-paren-literal",
    ),
    pytest.param(
        "def _admin_rows(*a: object) -> tuple[object]:\n    return (a,)\n\n\n"
        "(checks,) = _admin_rows(\n"
        "    c,\n"
        "    \"SELECT count() FROM system.query_log WHERE type = 'QueryFinish' \"\n"
        "    f\"AND user = '{u.name}' \"\n"
        "    \"AND query LIKE '%getSetting(%readonly%'\",\n"
        ")\n",
        "_admin_rows",
        "admin_rows",
        ["+def admin_rows(*a: object) -> tuple[object]:", "+(checks,) = admin_rows("],
        id="fstring-clickhouse",
    ),
    pytest.param(
        'M = type\n\n\nclass A(B, metaclass=M, x=")"):\n    pass\n\n\n'
        'try:\n    a = 1\nexcept E:\n    b = 2\nelse:\n    c = M("(")\nfinally:\n    d = ")"\n',
        "M",
        "N",
        ["+N = type", '+class A(B, metaclass=N, x=")"):', '+    c = N("(")'],
        id="class-keywords-and-try-else-finally",
    ),
    pytest.param(
        'def h() -> None:\n    a = 1\n    f(t"{a}(", ")")\n',
        "a",
        "b",
        ["+    b = 1", '+    f(t"{b}(", ")")'],
        id="tstring",
        marks=pytest.mark.skipif(sys.version_info < (3, 14), reason="t-strings"),
    ),
    pytest.param(
        'def f(s: str = "😀", p: A[F(d="(")] = None) -> str:\n    return str(p)\n',
        "p",
        "q",
        ['+def f(s: str = "😀", q: A[F(d="(")] = None) -> str:', "+    return str(q)"],
        id="non-ascii-before-annotation",
    ),
    pytest.param(
        "class Base:\n    pass\n\n\ndef first[T: Base = Base](x: T) -> T:\n    return x\n",
        "Base",
        "Root",
        ["+class Root:", "+def first[T: Root = Root](x: T) -> T:"],
        id="pep695-type-parameters",
        marks=pytest.mark.skipif(sys.version_info < (3, 13), reason="type parameter defaults"),
    ),
]


@pytest.mark.parametrize(("source", "name", "new_name", "added"), SCENARIOS)
def test_rename_handles_every_construct(
    project: Path, capsys: pytest.CaptureFixture[str], source: str, name: str, new_name: str, added: list[str]
) -> None:
    target = project / "pkg" / "m.py"
    target.write_text(source, encoding="utf-8")
    offset = m.start(1) if (m := re.search(rf"^\s*(?:def|class)\s+({re.escape(name)})\b", source, re.MULTILINE)) else source.index(name)
    assert _run(project, "rename", "--file", str(target), "--offset", str(offset), "--new-name", new_name) == 0
    out = readouterr(capsys).out.splitlines()
    for line in added:
        assert line in out


ASYNC_METHODS = (
    "class A:\n    async def get_model(self, x: int) -> None: ...\n\n\n"
    "class B(A):\n    async def get_model(self, x: int) -> None: ...\n\n\n"
    "async def f() -> None:\n    a = A()\n    await a.get_model(1)\n"
)
ASYNC_FUNCTION = (
    "async def fetch() -> int:\n    return 1\n\n\n"
    "async def g() -> int:\n    return await fetch() + await fetch()\n"
)


def _async_locators(text: str, name: str, symbol: str) -> list[list[str]]:
    definition = text.index(name)
    line = text.count("\n", 0, definition) + 1
    col = definition - text.rfind("\n", 0, definition)
    call = text.rindex(name)
    return [["--line", str(line), "--col", str(col)], ["--offset", str(definition)], ["--symbol", symbol],
            ["--offset", str(call)]]


@pytest.mark.parametrize("which", range(4), ids=["definition-line-col", "definition-offset", "symbol", "call-offset"])
@pytest.mark.parametrize(
    ("source", "name", "new_name", "symbol"),
    [(ASYNC_METHODS, "get_model", "get_dataset", "A.get_model"), (ASYNC_FUNCTION, "fetch", "load", "fetch")],
    ids=["method", "function"],
)
def test_async_definitions_rename_like_sync_ones(
    project: Path, source: str, name: str, new_name: str, symbol: str, which: int
) -> None:
    target = project / "pkg" / "m.py"
    target.write_text(source, encoding="utf-8")
    locator = _async_locators(source, name, symbol)[which]
    assert _run(project, "--apply", "rename", "--file", str(target), *locator, "--new-name", new_name) == 0
    assert target.read_text(encoding="utf-8") == source.replace(name, new_name)


def test_a_location_naming_no_symbol_is_the_cannot_rename_finding(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = file_tree(project)
    text = (project / "pkg" / "a.py").read_text()
    offset = text.index("\nclass")
    assert _run(project, "--apply", "rename", "--file", str(project / "pkg" / "a.py"), "--offset", str(offset),
                "--new-name", "x") == 1
    assert readouterr(capsys) == ("", entry_refusal(f"pkg/a.py offset {offset}", message("refactor.cannot-rename")) + "\n")
    assert file_tree(project) == before


ANNOTATED = (
    "from pkg.a import foo\n"
    "\n"
    'def f(p: F("(") = None):\n'
    "    a = 1\n"
    "    e = foo()\n"
    "    return g(a)\n"
)
CONCATENATED = 'from pkg.a import foo\n\n\ndef use() -> None:\n    x = foo()\n    y = f"{x}" "z"\n'


@pytest.mark.parametrize("text", [ANNOTATED, CONCATENATED], ids=["annotated-parameter", "concatenated-fstring"])
def test_a_rename_rewrites_every_module_spelling_it(project: Path, capsys: pytest.CaptureFixture[str], text: str) -> None:
    (project / "pkg" / "m.py").write_text(text)
    assert _rename_foo(project, "--apply") == 0
    assert readouterr(capsys).err == ""
    assert (project / "pkg" / "m.py").read_text() == text.replace("foo", "bar")
    assert (project / "pkg" / "a.py").read_text().startswith("def bar() -> int:")


def test_a_rename_located_in_a_using_module(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    annotated = 'def f(p: F("(") = None):\n    return p\n'
    sources = {
        "pkg/a.py": "def foo() -> int:\n    return 1\n\n\n" + annotated,
        "pkg/b.py": "from pkg.a import foo\n\n\ndef use() -> int:\n    return foo()\n\n\n" + annotated,
        "pkg/m.py": ANNOTATED,
    }
    for rel, text in sources.items():
        (project / rel).write_text(text)
    assert _rename_foo(project, "--apply", rel="pkg/m.py") == 0
    assert readouterr(capsys).err == ""
    for rel, text in sources.items():
        assert (project / rel).read_text() == text.replace("foo", "bar")


MOVE_FILES = {
    "pkg/sql/__init__.py": "",
    "pkg/sql/client.py": "X = 1\n",
    "pkg/database/__init__.py": "",
    "pkg/a.py": "import os\n\n\ndef f() -> str:\n    return os.sep\n\n\ndef g() -> str:\n    return f()\n",
    "pkg/b.py": '"""B."""\n',
    "use.py": "from pkg.a import f\nfrom pkg.sql import client\n\nprint(f(), client.X)\n",
}
SYMBOL_ARGV = ["move-symbol", "--file", "pkg/a.py", "--symbol", "f", "--dest", "pkg/b.py"]
MODULE_ARGV = ["move-module", "--module", "pkg/sql/client.py", "--dest", "pkg/database"]
SYMBOL_OUT = """Moving global <f>:


--- a/pkg/a.py
+++ b/pkg/a.py
@@ -1,8 +1,4 @@
-import os
-
-
-def f() -> str:
-    return os.sep
+from pkg.b import f
\x20
\x20
 def g() -> str:

--- a/pkg/b.py
+++ b/pkg/b.py
@@ -1 +1,6 @@
 \"\"\"B.\"\"\"
+import os
+
+
+def f() -> str:
+    return os.sep

--- a/use.py
+++ b/use.py
@@ -1,4 +1,4 @@
-from pkg.a import f
+from pkg.b import f
 from pkg.sql import client
\x20
 print(f(), client.X)



DRY-RUN. 3 file(s) would change. Re-run with --apply.
"""
MODULE_OUT = """Moving module <client>:


rename from pkg/sql/client.py
rename to pkg/database/client.py
--- a/use.py
+++ b/use.py
@@ -1,4 +1,4 @@
 from pkg.a import f
-from pkg.sql import client
+from pkg.database import client
\x20
 print(f(), client.X)



DRY-RUN. 2 file(s) would change. Re-run with --apply.
"""


@pytest.mark.parametrize(("argv", "out"), [(SYMBOL_ARGV, SYMBOL_OUT), (MODULE_ARGV, MODULE_OUT)],
                         ids=["move-symbol", "move-module"])
def test_a_move_prints_its_changes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                   capsys: pytest.CaptureFixture[str], argv: list[str], out: str) -> None:
    root = write_project(tmp_path / "proj", MOVE_FILES)
    assert run(root, argv, monkeypatch, capsys) == (0, out, "")


@pytest.mark.usefixtures("no_server")
@pytest.mark.parametrize("flags", [[], ["--apply"]], ids=["dry-run", "apply"])
@pytest.mark.parametrize("argv", [SYMBOL_ARGV, MODULE_ARGV], ids=["move-symbol", "move-module"])
def test_a_move_starts_no_language_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                          capsys: pytest.CaptureFixture[str], flags: list[str], argv: list[str]) -> None:
    root = write_project(tmp_path / "proj", MOVE_FILES)
    code, _out, err = run(root, [*flags, *argv], monkeypatch, capsys)
    assert (code, err) == (0, "")


@pytest.mark.parametrize(
    ("files", "argv", "touched"),
    [
        ({**MOVE_FILES, "ref.py": "import pkg.sql.client\n\nprint(pkg.sql.client.X)\n"}, MODULE_ARGV, "ref.py"),
        ({**MOVE_FILES, "pkg/sql/dialects.py": "from pkg.sql import client\n\nD = client.X\n"},
         ["move-module", "--module", "pkg/sql", "--dest", "pkg/database"], "pkg/sql/dialects.py"),
        (MOVE_FILES, ["move-module", "--module", "pkg/sql", "--dest", "pkg/database"], "pkg/sql/client.py"),
    ],
    ids=["reference-only-file", "child-of-a-moved-package", "unedited-moved-file"],
)
def test_a_file_changed_between_read_and_write_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    files: dict[str, str], argv: list[str], touched: str,
) -> None:
    root = write_project(tmp_path / "proj", files)
    original = writer.verify

    def touching(at: Path, writes: list[writer.FileWrite]) -> None:
        (root / touched).write_text((root / touched).read_text(encoding="utf-8") + "# edited\n", encoding="utf-8")
        original(at, writes)

    monkeypatch.setattr(writer, "verify", touching)
    before = file_tree(root)
    code, _out, err = run_raw(root, ["--apply", *argv], monkeypatch, capsys)
    assert code == 1
    assert err.endswith(message("refactor.file-changed", path=touched) + "\n")
    assert file_tree(root) == {**before, touched: before[touched] + b"# edited\n"}
