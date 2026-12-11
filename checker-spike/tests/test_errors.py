"""A sidecar's start failure, exit, crash, error answer and malformed answer map to `LanguageServerError` kinds
as `trmv.lang.LanguageServer` raises them, with the sidecar's stderr and exit code once the session stops."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from corpus import FIXTURES
from sidecar import SidecarLanguageServer
from trmv.lang import ExportRequest, LanguageServerError

FAKE = FIXTURES / "fake_sidecar.py"


def _server(root: Path, mode: str) -> SidecarLanguageServer:
    return SidecarLanguageServer(root, checker="ty", command=[sys.executable, str(FAKE), mode])


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "m.py").write_text("Base = 1\n", encoding="utf-8")
    return tmp_path


def test_a_missing_binary_fails_to_start(root: Path) -> None:
    missing = [str(root / "no-such-sidecar")]
    with pytest.raises(LanguageServerError) as info, SidecarLanguageServer(root, checker="ty", command=missing):
        pass
    assert info.value.kind == "start"


def test_an_exit_before_initialize_reports_its_code_and_stderr(root: Path) -> None:
    with pytest.raises(LanguageServerError) as info, _server(root, "exit-at-start"):
        pass
    assert (info.value.kind, info.value.code) == ("exit", 3)
    assert "boom at start" in info.value.stderr


def test_an_initialize_error_is_an_error(root: Path) -> None:
    with pytest.raises(LanguageServerError) as info, _server(root, "error-at-initialize"):
        pass
    assert info.value.kind == "error"
    assert "no workspace" in str(info.value)


def test_an_eof_after_initialize_is_an_exit(root: Path) -> None:
    path = root / "m.py"
    with _server(root, "eof-after-initialize") as server, pytest.raises(LanguageServerError) as info:
        server.definition(path, 0)
    assert (info.value.kind, info.value.code) == ("exit", 0)


def test_a_crash_mid_session_reports_its_code_and_stderr(root: Path) -> None:
    path = root / "m.py"
    request = ExportRequest(names=["Base"], files=[path])
    with _server(root, "crash-on-export") as server:
        server.open(path, "Base = 1\n")
        with pytest.raises(LanguageServerError) as info:
            server.export(request)
    assert (info.value.kind, info.value.code) == ("exit", 101)
    assert "panicked" in info.value.stderr


def test_an_error_answer_is_an_error(root: Path) -> None:
    path = root / "m.py"
    with _server(root, "error-answer") as server:
        server.open(path, "Base = 1\n")
        with pytest.raises(LanguageServerError) as info:
            server.definition(path, 0)
    assert info.value.kind == "error"
    assert "bad request" in str(info.value)


def test_a_malformed_answer_is_other(root: Path) -> None:
    path = root / "m.py"
    with _server(root, "malformed") as server, pytest.raises(LanguageServerError) as info:
        server.definition(path, 0)
    assert info.value.kind == "other"


def test_an_export_answer_of_the_wrong_shape_is_an_error(root: Path) -> None:
    path = root / "m.py"
    request = ExportRequest(names=["Base"], files=[path])
    with _server(root, "wrong-shape") as server:
        server.open(path, "Base = 1\n")
        with pytest.raises(LanguageServerError) as info:
            server.export(request)
    assert info.value.kind == "error"


def test_an_occurrence_that_does_not_spell_its_name_is_other(root: Path) -> None:
    path = root / "m.py"
    request = ExportRequest(names=["Nope"], files=[path])
    with _server(root, "misspelled") as server:
        server.open(path, "Base = 1\n")
        with pytest.raises(LanguageServerError) as info:
            server.export(request)
    assert info.value.kind == "other"


def test_opens_and_changes_reach_the_sidecar_with_versions_in_order(root: Path, tmp_path: Path) -> None:
    log, path = tmp_path / "requests.jsonl", root / "m.py"
    command = [sys.executable, str(FAKE), "log", str(log)]
    with SidecarLanguageServer(root, checker="ty", command=command) as server:
        server.open(path, "a = 1\n")
        server.open(path, "a = 1\n")
        server.change(path, "a = 2\n")
        server.open(path, "a = 2\n")
        server.open(path, "a = 3\n")
        server.export(ExportRequest(names=["a"], files=[path]))
    sent = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [(r["method"], r["params"].get("version"), r["params"].get("text")) for r in sent] == [
        ("initialize", None, None), ("open", 1, "a = 1\n"), ("change", 2, "a = 2\n"), ("change", 3, "a = 3\n"),
        ("export", None, None), ("shutdown", None, None)]
    assert {r["params"].get("path") for r in sent if r["method"] in ("open", "change")} == {str(path)}
