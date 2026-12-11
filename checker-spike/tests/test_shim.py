"""The `sitecustomize` shim runs the unchanged trmv on a core: under `CHECKER_SPIKE`, `trmv-refactor` and
`trmv-compliance --attr` instantiate the sidecar class, which every by-name import of `LanguageServer` binds; without
it, the real class."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from checker_spike_hook import CHECKER_ENV, MARKER_ENV, RECORD_ENV, shim_env
from conftest import plain_env, require_core
from corpus import CORES, TRMV_BIN

REAL = "trmv.lang.language_server.LanguageServer"
SIDECAR = "sidecar.SidecarLanguageServer"
RENAME = ["trmv-refactor", "rename", "--file", "pkg/model.py", "--symbol", "Model.columns", "--new-name", "fields"]
COMPLIANCE = ["trmv-compliance", "--select", "attr-blindspot", "--attr", "columns", "pkg"]
BINDINGS = """
import json
import trmv.lang, trmv.lang.language_server
from trmv.refactor import literal_rename, occurrence_index
found = [trmv.lang.LanguageServer, trmv.lang.language_server.LanguageServer, literal_rename.LanguageServer,
         occurrence_index.LanguageServer]
print(json.dumps({"same": all(c is found[0] for c in found), "class": f"{found[0].__module__}.{found[0].__qualname__}"}))
"""


def _run(argv: list[str], cwd: Path, env: dict[str, str], cache: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(TRMV_BIN / argv[0]), *argv[1:]], cwd=cwd, env={**env, "LA_CACHE_DIR": str(cache)},
                          capture_output=True, text=True, check=False, timeout=300)


def _marks(marker: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in marker.read_text(encoding="utf-8").splitlines()] if marker.exists() else []


@pytest.mark.parametrize("argv", [RENAME, COMPLIANCE], ids=["refactor", "compliance"])
@pytest.mark.parametrize("core", CORES)
def test_a_core_is_instantiated_under_checker_spike(core: str, argv: list[str], project: Path, tmp_path: Path) -> None:
    require_core(core)
    marker = tmp_path / "marker.jsonl"
    _run(argv, project, shim_env(core, marker=marker, base=plain_env()), tmp_path / "cache")
    marks = _marks(marker)
    assert marks
    assert {(m["checker"], m["impl"]) for m in marks} == {(core, SIDECAR)}


@pytest.mark.parametrize("argv", [RENAME, COMPLIANCE], ids=["refactor", "compliance"])
def test_without_checker_spike_the_real_class_runs_unchanged(argv: list[str], project: Path, tmp_path: Path) -> None:
    marker = tmp_path / "marker.jsonl"
    shimmed = _run(argv, project, shim_env("basedpyright", marker=marker, base=plain_env()), tmp_path / "c1")
    plain = _run(argv, project, plain_env(), tmp_path / "c2")
    assert {(m["checker"], m["impl"]) for m in _marks(marker)} == {("basedpyright", REAL)}
    assert (shimmed.returncode, shimmed.stdout, shimmed.stderr) == (plain.returncode, plain.stdout, plain.stderr)


def _bindings(env: dict[str, str]) -> dict[str, object]:
    done = subprocess.run([str(TRMV_BIN / "python"), "-c", BINDINGS], env=env, capture_output=True, text=True,
                          check=True)
    return json.loads(done.stdout)


@pytest.mark.parametrize("core", CORES)
def test_every_by_name_import_binds_the_sidecar_class(core: str) -> None:
    assert _bindings(shim_env(core, base=plain_env())) == {"same": True, "class": SIDECAR}


def test_without_checker_spike_every_by_name_import_binds_the_real_class() -> None:
    assert _bindings(shim_env("basedpyright", base=plain_env())) == {"same": True, "class": REAL}


def test_shim_env_drops_hook_variables_it_was_not_asked_for(tmp_path: Path) -> None:
    base = {**plain_env(), CHECKER_ENV: "ty", MARKER_ENV: "x", RECORD_ENV: "y"}
    env = shim_env("basedpyright", base=base)
    assert CHECKER_ENV not in env
    assert MARKER_ENV not in env
    assert RECORD_ENV not in env
    env = shim_env("pyrefly", marker=tmp_path / "m", record=tmp_path / "r", base=base)
    assert (env[CHECKER_ENV], env[MARKER_ENV], env[RECORD_ENV]) == ("pyrefly", str(tmp_path / "m"), str(tmp_path / "r"))
