"""The refused Python cycles fail at import for real: each fixture's moved result, imported from every entry."""

import subprocess
import sys
from pathlib import Path

import pytest

# The issue's `move-symbol --file pkg/big.py --symbol helper --dest pkg/helpers.py`, as trmv 0.16.0 wrote it.
MOVED_SYMBOL = {
    "pkg/__init__.py": "from pkg.big import top\n",
    "pkg/big.py": 'from pkg.helpers import helper\n_SEP = ","\n\n\ndef top():\n    return helper(["a", "b"])\n',
    "pkg/helpers.py": '"""Helpers."""\nfrom pkg.big import _SEP\n\n\ndef helper(items):\n    return _SEP.join(items)\n',
}
# `move-module --module pkg/a/mod.py --dest pkg/b`, as trmv 0.16.0 wrote it.
MOVED_MODULE = {
    "pkg/__init__.py": "",
    "pkg/a/__init__.py": "",
    "pkg/b/__init__.py": "from pkg.x import use\n",
    "pkg/b/mod.py": "def run():\n    return 1\n",
    "pkg/x.py": "from pkg.b import mod\n\n\ndef use():\n    return mod.run()\n",
}


def _import(root: Path, files: dict[str, str], entry: str) -> subprocess.CompletedProcess[str]:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    script = f"import sys; sys.path.insert(0, ''); import {entry}"
    return subprocess.run([sys.executable, "-I", "-c", script], cwd=root, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("entry", ["pkg", "pkg.big", "pkg.helpers"])
def test_moved_symbol_fails_from_every_entry(tmp_path, entry):
    result = _import(tmp_path, MOVED_SYMBOL, entry)
    assert result.returncode != 0
    assert "ImportError: cannot import name" in result.stderr


def test_moved_module_fails_entered_through_the_importer(tmp_path):
    result = _import(tmp_path, MOVED_MODULE, "pkg.x")
    assert result.returncode != 0
    assert "ImportError: cannot import name" in result.stderr
