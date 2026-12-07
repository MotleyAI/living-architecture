"""Cache isolation: runs alternating between checkers on one input each get a new `LA_CACHE_DIR`, so each computes
its export (as its transcript shows) and none is served another checker's entry."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import require_core
from recorder import read_transcript
from runs import RunResult, run_command

RENAME = ["trmv-refactor", "rename", "--file", "pkg/model.py", "--symbol", "Model.columns", "--new-name", "fields"]


def _exports(run: RunResult) -> int:
    return sum(c.method == "export" for s in read_transcript(run.transcript).sessions for c in s.calls)


@pytest.mark.parametrize("core", ["ty", "pyrefly"])
def test_alternating_checkers_each_compute_their_export(core: str, project: Path, tmp_path: Path) -> None:
    require_core(core)
    order = ["basedpyright", core, "basedpyright", core]
    runs = [run_command(RENAME, cwd=project, checker=c, scratch=tmp_path) for c in order]
    assert [r.checker for r in runs] == order
    assert len({r.cache_dir for r in runs}) == len(runs)
    assert all(r.cache_dir.is_relative_to(tmp_path) for r in runs)
    assert [_exports(r) > 0 for r in runs] == [True] * len(runs)


def test_a_shared_cache_dir_serves_the_second_run_and_the_transcript_shows_it(project: Path, tmp_path: Path) -> None:
    shared = tmp_path / "shared"
    first = run_command(RENAME, cwd=project, checker="basedpyright", scratch=tmp_path, cache_dir=shared)
    second = run_command(RENAME, cwd=project, checker="basedpyright", scratch=tmp_path, cache_dir=shared)
    assert (first.cache_dir, second.cache_dir) == (shared, shared)
    assert first.transcript != second.transcript
    assert (_exports(first) > 0, _exports(second)) == (True, 0)
    assert (first.exit, first.stdout) == (second.exit, second.stdout)
