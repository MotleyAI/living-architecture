"""The project model over fixed layouts: source folders, module names, module lookup and the PEP-263 coding cookie."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import TypedDict

import pytest

from trmv.refactor import python_project
from trmv.refactor.python_project import ProjectLayout, read_str_coding

# Each layout: files (empty unless given) and symlinks (link -> target, relative to the root).
LAYOUTS: dict[str, tuple[dict[str, str], dict[str, str]]] = {
    "nested-packages": ({
        "pkg/__init__.py": "", "pkg/sub/__init__.py": "", "pkg/sub/m.py": "", "pkg/sub/deep/__init__.py": "",
        "tool.py": "",
    }, {}),
    "src-and-scripts": ({
        "src/app/__init__.py": "", "src/app/core.py": "", "scripts/run.py": "", "scripts/helpers/util.py": "",
    }, {}),
    "namespace-packages": ({"ns/m.py": "", "ns/inner/x.py": "", "top.py": ""}, {}),
    "package-beside-module": ({"pkg/__init__.py": "", "pkg/a.py": "", "pkg.py": "", "lib/pkg.py": ""}, {}),
    "stubs": ({
        "pkg/__init__.py": "", "pkg/stub.pyi": "", "pkg/both.py": "", "pkg/both.pyi": "", "typings/lib.pyi": "",
        "only_stubs/x.pyi": "",
    }, {}),
    "symlinked-directory": ({"real/pkg/__init__.py": "", "real/pkg/m.py": ""}, {"linked": "real"}),
    "duplicate-dotted-modules": ({
        "src/dup/__init__.py": "", "src/dup/a.py": "", "lib/dup/__init__.py": "", "lib/dup/b.py": "",
        "src/same.py": "", "lib/same.py": "",
    }, {}),
    "ignored-directories": ({
        "pkg/__init__.py": "", ".venv/lib/site/x/__init__.py": "", "venv/y/__init__.py": "", ".git/hooks/z.py": "",
        ".tox/t.py": "", ".mypy_cache/c.py": "", "build/b/__init__.py": "", "node_modules/n/__init__.py": "",
        "pkg/__pycache__/m.py": "",
    }, {}),
    "root-package": ({"__init__.py": "", "a.py": "", "sub/__init__.py": "", "sub/b.py": ""}, {}),
    "shadowing-installed": ({"yaml/__init__.py": "", "json.py": "", "app/main.py": ""}, {}),
}


class Expected(TypedDict):
    """A layout's source folders, module names by path, and each dotted name's lookup per folder: no folder, each
    source folder in order, then the root. A path outside the root is relative to its `sys.path` entry."""

    source_folders: list[str]
    modnames: dict[str, str]
    lookups: dict[str, list[str | None]]


EXPECTED: dict[str, Expected] = {
    'duplicate-dotted-modules': Expected(
        source_folders=['lib', 'src'],
        modnames={
            'lib': 'lib',
            'lib/dup': 'dup',
            'lib/dup/__init__.py': 'dup',
            'lib/dup/b.py': 'dup.b',
            'lib/same.py': 'same',
            'src': 'src',
            'src/dup': 'dup',
            'src/dup/__init__.py': 'dup',
            'src/dup/a.py': 'dup.a',
            'src/same.py': 'same',
        },
        lookups={
            'dup': ['lib/dup', 'lib/dup', 'lib/dup', 'lib/dup'],
            'dup.a': ['src/dup/a.py', 'src/dup/a.py', 'src/dup/a.py', 'src/dup/a.py'],
            'dup.b': ['lib/dup/b.py', 'lib/dup/b.py', 'lib/dup/b.py', 'lib/dup/b.py'],
            'json': ['<sys.path>/json', '<sys.path>/json', '<sys.path>/json', '<sys.path>/json'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'lib': [None, None, None, 'lib'],
            'missing': [None, None, None, None],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None, None],
            'pkg.missing': [None, None, None, None],
            'pkg.sub.missing.deeper': [None, None, None, None],
            'same': ['lib/same.py', 'lib/same.py', 'lib/same.py', 'lib/same.py'],
            'src': [None, None, None, 'src'],
            'yaml': ['<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml'],
        },
    ),
    'ignored-directories': Expected(
        source_folders=['.'],
        modnames={
            '.git': '.git',
            '.git/hooks': 'hooks',
            '.git/hooks/z.py': 'z',
            '.mypy_cache': '.mypy_cache',
            '.mypy_cache/c.py': 'c',
            '.tox': '.tox',
            '.tox/t.py': 't',
            '.venv': '.venv',
            '.venv/lib': 'lib',
            '.venv/lib/site': 'site',
            '.venv/lib/site/x': 'x',
            '.venv/lib/site/x/__init__.py': 'x',
            'build': 'build',
            'build/b': 'b',
            'build/b/__init__.py': 'b',
            'node_modules': 'node_modules',
            'node_modules/n': 'n',
            'node_modules/n/__init__.py': 'n',
            'pkg': 'pkg',
            'pkg/__init__.py': 'pkg',
            'pkg/__pycache__': 'pkg.__pycache__',
            'pkg/__pycache__/m.py': 'm',
            'venv': 'venv',
            'venv/y': 'y',
            'venv/y/__init__.py': 'y',
        },
        lookups={
            '.git': [None, None, None],
            '.mypy_cache': [None, None, None],
            '.tox': [None, None, None],
            '.venv': ['venv', 'venv', 'venv'],
            'b': [None, None, None],
            'build': ['build', 'build', 'build'],
            'c': [None, None, None],
            'hooks': [None, None, None],
            'json': ['<sys.path>/json', '<sys.path>/json', '<sys.path>/json'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'lib': [None, None, None],
            'm': [None, None, None],
            'missing': [None, None, None],
            'n': [None, None, None],
            'node_modules': ['node_modules', 'node_modules', 'node_modules'],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None],
            'pkg': ['pkg', 'pkg', 'pkg'],
            'pkg.__pycache__': ['pkg/__pycache__', 'pkg/__pycache__', 'pkg/__pycache__'],
            'pkg.missing': [None, None, None],
            'pkg.sub.missing.deeper': [None, None, None],
            'site': ['<sys.path>/site.py', '<sys.path>/site.py', '<sys.path>/site.py'],
            't': [None, None, None],
            'venv': ['venv', 'venv', 'venv'],
            'x': [None, None, None],
            'y': [None, None, None],
            'yaml': ['<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml'],
            'z': [None, None, None],
        },
    ),
    'namespace-packages': Expected(
        source_folders=['.', 'ns', 'ns/inner'],
        modnames={
            'ns': 'ns',
            'ns/inner': 'inner',
            'ns/inner/x.py': 'x',
            'ns/m.py': 'm',
            'top.py': 'top',
        },
        lookups={
            'inner': ['ns/inner', 'ns/inner', 'ns/inner', 'ns/inner', 'ns/inner'],
            'json': ['<sys.path>/json', '<sys.path>/json', '<sys.path>/json', '<sys.path>/json', '<sys.path>/json'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'm': ['ns/m.py', 'ns/m.py', 'ns/m.py', 'ns/m.py', 'ns/m.py'],
            'missing': [None, None, None, None, None],
            'ns': ['ns', 'ns', 'ns', 'ns', 'ns'],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None, None, None],
            'pkg.missing': [None, None, None, None, None],
            'pkg.sub.missing.deeper': [None, None, None, None, None],
            'top': ['top.py', 'top.py', 'top.py', 'top.py', 'top.py'],
            'x': ['ns/inner/x.py', 'ns/inner/x.py', 'ns/inner/x.py', 'ns/inner/x.py', 'ns/inner/x.py'],
            'yaml': ['<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml'],
        },
    ),
    'nested-packages': Expected(
        source_folders=['.'],
        modnames={
            'pkg': 'pkg',
            'pkg/__init__.py': 'pkg',
            'pkg/sub': 'pkg.sub',
            'pkg/sub/__init__.py': 'pkg.sub',
            'pkg/sub/deep': 'pkg.sub.deep',
            'pkg/sub/deep/__init__.py': 'pkg.sub.deep',
            'pkg/sub/m.py': 'pkg.sub.m',
            'tool.py': 'tool',
        },
        lookups={
            'json': ['<sys.path>/json', '<sys.path>/json', '<sys.path>/json'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'missing': [None, None, None],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None],
            'pkg': ['pkg', 'pkg', 'pkg'],
            'pkg.missing': [None, None, None],
            'pkg.sub': ['pkg/sub', 'pkg/sub', 'pkg/sub'],
            'pkg.sub.deep': ['pkg/sub/deep', 'pkg/sub/deep', 'pkg/sub/deep'],
            'pkg.sub.m': ['pkg/sub/m.py', 'pkg/sub/m.py', 'pkg/sub/m.py'],
            'pkg.sub.missing.deeper': [None, None, None],
            'tool': ['tool.py', 'tool.py', 'tool.py'],
            'yaml': ['<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml'],
        },
    ),
    'package-beside-module': Expected(
        source_folders=['.'],
        modnames={
            'lib': 'lib',
            'lib/pkg.py': 'pkg',
            'pkg': 'pkg',
            'pkg.py': 'pkg',
            'pkg/__init__.py': 'pkg',
            'pkg/a.py': 'pkg.a',
        },
        lookups={
            'json': ['<sys.path>/json', '<sys.path>/json', '<sys.path>/json'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'lib': ['lib', 'lib', 'lib'],
            'missing': [None, None, None],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None],
            'pkg': ['pkg', 'pkg', 'pkg'],
            'pkg.a': ['pkg/a.py', 'pkg/a.py', 'pkg/a.py'],
            'pkg.missing': [None, None, None],
            'pkg.sub.missing.deeper': [None, None, None],
            'yaml': ['<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml'],
        },
    ),
    'root-package': Expected(
        source_folders=['.'],
        modnames={
            '__init__.py': '',
            'a.py': 'a',
            'sub': 'sub',
            'sub/__init__.py': 'sub',
            'sub/b.py': 'sub.b',
        },
        lookups={
            '': ['.', '.', '.'],
            'a': ['a.py', 'a.py', 'a.py'],
            'json': ['<sys.path>/json', '<sys.path>/json', '<sys.path>/json'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'missing': [None, None, None],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None],
            'pkg.missing': [None, None, None],
            'pkg.sub.missing.deeper': [None, None, None],
            'sub': ['sub', 'sub', 'sub'],
            'sub.b': ['sub/b.py', 'sub/b.py', 'sub/b.py'],
            'yaml': ['<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml'],
        },
    ),
    'shadowing-installed': Expected(
        source_folders=['.'],
        modnames={
            'app': 'app',
            'app/main.py': 'main',
            'json.py': 'json',
            'yaml': 'yaml',
            'yaml/__init__.py': 'yaml',
        },
        lookups={
            'app': ['app', 'app', 'app'],
            'json': ['json.py', 'json.py', 'json.py'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'main': [None, None, None],
            'missing': [None, None, None],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None],
            'pkg.missing': [None, None, None],
            'pkg.sub.missing.deeper': [None, None, None],
            'yaml': ['yaml', 'yaml', 'yaml'],
        },
    ),
    'src-and-scripts': Expected(
        source_folders=['scripts', 'scripts/helpers', 'src'],
        modnames={
            'scripts': 'scripts',
            'scripts/helpers': 'helpers',
            'scripts/helpers/util.py': 'util',
            'scripts/run.py': 'run',
            'src': 'src',
            'src/app': 'app',
            'src/app/__init__.py': 'app',
            'src/app/core.py': 'app.core',
        },
        lookups={
            'app': ['src/app', 'src/app', 'src/app', 'src/app', 'src/app'],
            'app.core': ['src/app/core.py', 'src/app/core.py', 'src/app/core.py', 'src/app/core.py', 'src/app/core.py'],
            'helpers': ['scripts/helpers', 'scripts/helpers', 'scripts/helpers', 'scripts/helpers', 'scripts/helpers'],
            'json': ['<sys.path>/json', '<sys.path>/json', '<sys.path>/json', '<sys.path>/json', '<sys.path>/json'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'missing': [None, None, None, None, None],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None, None, None],
            'pkg.missing': [None, None, None, None, None],
            'pkg.sub.missing.deeper': [None, None, None, None, None],
            'run': ['scripts/run.py', 'scripts/run.py', 'scripts/run.py', 'scripts/run.py', 'scripts/run.py'],
            'scripts': [None, None, None, None, 'scripts'],
            'src': [None, None, None, None, 'src'],
            'util': ['scripts/helpers/util.py', 'scripts/helpers/util.py', 'scripts/helpers/util.py', 'scripts/helpers/util.py', 'scripts/helpers/util.py'],
            'yaml': ['<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml'],
        },
    ),
    'stubs': Expected(
        source_folders=['.'],
        modnames={
            'only_stubs': 'only_stubs',
            'only_stubs/x.pyi': 'x.',
            'pkg': 'pkg',
            'pkg/__init__.py': 'pkg',
            'pkg/both.py': 'pkg.both',
            'pkg/both.pyi': 'pkg.both.',
            'pkg/stub.pyi': 'pkg.stub.',
            'typings': 'typings',
            'typings/lib.pyi': 'lib.',
        },
        lookups={
            'json': ['<sys.path>/json', '<sys.path>/json', '<sys.path>/json'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'lib.': [None, None, None],
            'missing': [None, None, None],
            'only_stubs': ['only_stubs', 'only_stubs', 'only_stubs'],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None],
            'pkg': ['pkg', 'pkg', 'pkg'],
            'pkg.both': ['pkg/both.py', 'pkg/both.py', 'pkg/both.py'],
            'pkg.both.': [None, None, None],
            'pkg.missing': [None, None, None],
            'pkg.stub.': [None, None, None],
            'pkg.sub.missing.deeper': [None, None, None],
            'typings': ['typings', 'typings', 'typings'],
            'x.': [None, None, None],
            'yaml': ['<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml'],
        },
    ),
    'symlinked-directory': Expected(
        source_folders=['real'],
        modnames={
            'linked': 'linked',
            'linked/pkg': 'pkg',
            'linked/pkg/__init__.py': 'pkg',
            'linked/pkg/m.py': 'pkg.m',
            'real': 'real',
            'real/pkg': 'pkg',
            'real/pkg/__init__.py': 'pkg',
            'real/pkg/m.py': 'pkg.m',
        },
        lookups={
            'json': ['<sys.path>/json', '<sys.path>/json', '<sys.path>/json'],
            'json.decoder': ['<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py', '<sys.path>/json/decoder.py'],
            'linked': [None, None, 'linked'],
            'missing': [None, None, None],
            'os': ['<sys.path>/os.py', '<sys.path>/os.py', '<sys.path>/os.py'],
            'os.path': [None, None, None],
            'pkg': ['real/pkg', 'real/pkg', 'real/pkg'],
            'pkg.m': ['real/pkg/m.py', 'real/pkg/m.py', 'real/pkg/m.py'],
            'pkg.missing': [None, None, None],
            'pkg.sub.missing.deeper': [None, None, None],
            'real': [None, None, 'real'],
            'yaml': ['<sys.path>/yaml', '<sys.path>/yaml', '<sys.path>/yaml'],
        },
    ),
}


def _layout(root: Path, name: str) -> Path:
    files, links = LAYOUTS[name]
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    for link, target in links.items():
        os.symlink(root / target, root / link, target_is_directory=True)
    return root


def _paths(root: Path) -> list[str]:
    """Every file and directory under `root` (symlinks followed), as relative paths."""
    out: list[str] = []
    for current, dirs, files in os.walk(root, followlinks=True):
        base = Path(current).relative_to(root)
        out += [(base / d).as_posix() for d in dirs] + [(base / f).as_posix() for f in files]
    return sorted(out)


def _where(root: Path, path: Path) -> str:
    if path == root or root in path.parents:
        return path.relative_to(root).as_posix() or "."
    entry = max((Path(e) for e in sys.path if e and path.is_relative_to(e)), key=lambda e: len(e.parts))
    return "<sys.path>/" + path.relative_to(entry).as_posix()


@pytest.fixture(params=sorted(LAYOUTS))
def layout(request: pytest.FixtureRequest, tmp_path: Path) -> tuple[Path, ProjectLayout, Expected]:
    name: str = request.param
    root = _layout(tmp_path / "proj", name)
    return root, ProjectLayout(root), EXPECTED[name]


def test_source_folders(layout: tuple[Path, ProjectLayout, Expected]) -> None:
    root, ours, expected = layout
    assert [_where(root, f) for f in ours.source_folders()] == expected["source_folders"]


def test_listing_order_does_not_matter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    listdir = os.listdir
    monkeypatch.setattr(python_project.os, "listdir", lambda path: sorted(listdir(path), reverse=True))
    root = _layout(tmp_path / "proj", "duplicate-dotted-modules")
    ours = ProjectLayout(root)
    assert [_where(root, f) for f in ours.source_folders()] == ["lib", "src"]
    assert [_where(root, p) for p in (ours.find_module("dup"), ours.find_module("same")) if p] == ["lib/dup", "lib/same.py"]


def test_module_names(layout: tuple[Path, ProjectLayout, Expected]) -> None:
    root, ours, expected = layout
    paths = [rel for rel in _paths(root) if rel.endswith((".py", ".pyi")) or (root / rel).is_dir()]
    assert {rel: ours.modname(root / rel) for rel in paths} == expected["modnames"]


def test_module_lookup(layout: tuple[Path, ProjectLayout, Expected]) -> None:
    root, ours, expected = layout
    folders = [None, *ours.source_folders(), root]

    def find(name: str, folder: Path | None) -> str | None:
        found = ours.find_module(name, folder=folder)
        return _where(root, found) if found is not None else None

    assert {name: [find(name, f) for f in folders] for name in expected["lookups"]} == expected["lookups"]


COOKIES: list[tuple[bytes, str | None]] = [
    (b'# -*- coding: latin-1 -*-\nx = 1\n', 'latin-1'),
    (b'#!/usr/bin/env python\n# vim: set fileencoding=utf-8 :\n', 'utf-8'),
    (b'x = 1\ny = 2\n# coding: latin-1\n', None),
    (b'x = 1\n', None),
    (b'', None),
    (b'# coding=  utf-8\n', 'utf-8'),
    (b'# coding:\n', None),
    (b'# coding: nosuch\n', 'nosuch'),
    (b'\xef\xbb\xbf# coding: utf-8\n', None),
    (b'# coding: latin-1\r\nx = 1\r\n', 'latin-1'),
    (b'\t\x0c# coding: cp1252\n', 'cp1252'),
    (b'x = 1  # coding: latin-1\n', None),
    (b'# coding: utf_8.x-y\n', 'utf_8'),
]


@pytest.mark.parametrize(("source", "coding"), COOKIES, ids=range(len(COOKIES)))
def test_coding_cookie(source: bytes, coding: str | None) -> None:
    assert read_str_coding(source) == coding
    assert read_str_coding(source.decode("latin-1")) == coding


def test_resources_leave_out_ignored_and_symlinked_entries(tmp_path: Path) -> None:
    for rel in ("pkg/sub/a.py", "pkg/notes.md", ".venv/lib/x.py", "pkg/a.pyc", "top.py"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("")
    try:
        os.symlink("top.py", tmp_path / "link.py")
        os.symlink("pkg", tmp_path / "linked", target_is_directory=True)
    except (OSError, NotImplementedError):
        pass
    assert sorted(ProjectLayout(tmp_path).resources()) == [
        ("pkg", True), ("pkg/notes.md", False), ("pkg/sub", True), ("pkg/sub/a.py", False), ("top.py", False)]
