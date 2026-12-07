"""Python import-time edges: the imports that run when a module loads, as file edges of the project's modules."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from trmv import lang
from trmv.lang import SourceModule

if TYPE_CHECKING:
    from trmv.lang import ImportTimeEdge


def _modules(root: Path, files: dict[str, str]) -> list[SourceModule]:
    out = []
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
        parts = rel.removesuffix(".py").split("/")
        is_package = parts[-1] == "__init__"
        out.append(SourceModule(module=".".join(parts[:-1] if is_package else parts), path=root / rel,
                                is_package=is_package))
    return out


def _edges(root: Path, files: dict[str, str]) -> list[ImportTimeEdge]:
    return lang.import_time_edges(_modules(root, files))


def _targets(root: Path, files: dict[str, str], importer: str) -> set[str]:
    return {e.target.relative_to(root).as_posix() for e in _edges(root, files) if e.importer == root / importer}


PKG = {"pkg/__init__.py": "", "pkg/b.py": "X = 1\n"}


def test_plain_dotted_import(tmp_path):
    files = {"app/__init__.py": "", "pkg/__init__.py": "", "pkg/sub/__init__.py": "", "pkg/sub/mod.py": "",
             "app/run.py": "import pkg.sub.mod\n"}
    assert _targets(tmp_path, files, "app/run.py") == {"pkg/sub/mod.py", "pkg/sub/__init__.py", "pkg/__init__.py"}


def test_own_ancestor_package(tmp_path):
    files = {"pkg/__init__.py": "", "pkg/helpers.py": "", "pkg/big.py": "import pkg.helpers\n"}
    assert _targets(tmp_path, files, "pkg/big.py") == {"pkg/helpers.py"}


def test_function_body_import(tmp_path):
    files = {**PKG, "pkg/a.py": "def f():\n    import pkg.b\n    return pkg.b.X\n"}
    assert _targets(tmp_path, files, "pkg/a.py") == set()


@pytest.mark.parametrize(
    "source",
    [
        "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    from pkg.b import X\n",
        "import typing\n\nif typing.TYPE_CHECKING:\n    from pkg.b import X\n",
        "from typing import TYPE_CHECKING as TC\n\nif TC:\n    from pkg.b import X\n",
    ],
    ids=["name", "attribute", "alias"],
)
def test_type_checking_import(tmp_path, source):
    assert _targets(tmp_path, {**PKG, "pkg/a.py": source}, "pkg/a.py") == set()


def test_type_checking_else_branch_runs(tmp_path):
    source = "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    pass\nelse:\n    from pkg.b import X\n"
    assert _targets(tmp_path, {**PKG, "pkg/a.py": source}, "pkg/a.py") == {"pkg/b.py"}


def test_main_block_import(tmp_path):
    source = 'if __name__ == "__main__":\n    from pkg.b import X\n    print(X)\n'
    assert _targets(tmp_path, {**PKG, "pkg/a.py": source}, "pkg/a.py") == set()


@pytest.mark.parametrize(
    "source",
    [
        "from pkg.b import X\n",
        "class C:\n    from pkg.b import X\n",
        "import sys\n\nif sys.platform:\n    from pkg.b import X\n",
        "try:\n    from pkg.b import X\nexcept ImportError:\n    X = 0\n",
        "import contextlib\n\nwith contextlib.suppress(ImportError):\n    from pkg.b import X\n",
        "for _ in range(1):\n    from pkg.b import X\n",
        "while True:\n    from pkg.b import X\n    break\n",
    ],
    ids=["module", "class-body", "if", "try", "with", "for", "while"],
)
def test_import_that_runs_at_load(tmp_path, source):
    assert _targets(tmp_path, {**PKG, "pkg/a.py": source}, "pkg/a.py") == {"pkg/b.py"}


def test_from_import_of_a_submodule_targets_it(tmp_path):
    files = {"pkg/__init__.py": "", "pkg/b/__init__.py": "", "pkg/b/mod.py": "", "pkg/x.py": "from pkg.b import mod\n"}
    assert _targets(tmp_path, files, "pkg/x.py") == {"pkg/b/mod.py", "pkg/b/__init__.py"}


def test_from_import_of_a_name_targets_its_module(tmp_path):
    files = {**PKG, "pkg/a.py": "from pkg.b import X\n"}
    [edge] = _edges(tmp_path, files)
    assert (edge.target, edge.module, edge.name, edge.line) == (tmp_path / "pkg/b.py", "pkg.b", "X", 1)


def test_relative_import(tmp_path):
    files = {**PKG, "pkg/a.py": '"""A."""\nfrom .b import X\n'}
    [edge] = _edges(tmp_path, files)
    assert (edge.importer, edge.target, edge.module, edge.name, edge.line) == (
        tmp_path / "pkg/a.py", tmp_path / "pkg/b.py", "pkg.b", "X", 2)


def test_relative_import_from_a_package_initializer(tmp_path):
    files = {"pkg/__init__.py": "from .b import X\n", "pkg/b.py": "X = 1\n"}
    assert _targets(tmp_path, files, "pkg/__init__.py") == {"pkg/b.py"}


@pytest.mark.parametrize(
    ("source", "name"),
    [("import pkg.b\n", None), ("from pkg.b import *\n", "*")],
    ids=["plain", "star"],
)
def test_imported_name(tmp_path, source, name):
    [edge] = _edges(tmp_path, {**PKG, "pkg/a.py": source})
    assert (edge.module, edge.name) == ("pkg.b", name)


def test_each_name_of_one_statement_is_an_edge(tmp_path):
    files = {**PKG, "pkg/a.py": "from pkg.b import X, Y\n"}
    assert sorted(e.name for e in _edges(tmp_path, files) if e.name is not None) == ["X", "Y"]


def test_import_outside_the_project_makes_no_edge(tmp_path):
    files = {**PKG, "pkg/a.py": "import os\nfrom json import loads\n"}
    assert _targets(tmp_path, files, "pkg/a.py") == set()


@pytest.mark.parametrize(
    "source",
    [
        "def f():\n    import pkg.b\n",
        'if __name__ == "__main__":\n    import pkg.b\n',
        "class C:\n    import pkg.b\n",
    ],
    ids=["in-function", "main-block", "in-class"],
)
def test_import_targets_keeps_every_runtime_import(tmp_path, source):
    [module] = [m for m in _modules(tmp_path, {**PKG, "pkg/a.py": source}) if m.module == "pkg.a"]
    assert "pkg.b" in lang.import_targets(module)


def test_import_targets_still_leaves_type_checking_out(tmp_path):
    source = "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    import pkg.b\n"
    [module] = [m for m in _modules(tmp_path, {**PKG, "pkg/a.py": source}) if m.module == "pkg.a"]
    assert "pkg.b" not in lang.import_targets(module)
