"""Session transcripts: a recorded basedpyright session (opens, changes, exports, definitions, diagnostics, their
answers and the run's environment) replays to the same answers through basedpyright; replay to another server
diffs every answer field by field; a probe's follow-up requests replay in their recorded order."""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path
from types import TracebackType
from typing import Any, Self

import pytest
from checker_spike_hook import shim_env
from conftest import plain_env, read, server_factory
from contract_cases import FILES, M, U
from corpus import REPO, TRMV_BIN
from recorder import (
    Call,
    Environment,
    RecordingLanguageServer,
    Session,
    Transcript,
    read_transcript,
)
from replay import ERROR_FIELD, MISSING, FieldDiff, replay
from trmv.lang import (
    Diagnostic,
    ExportRequest,
    LanguageServer,
    LanguageServerError,
    OccurrenceIndex,
    Span,
)

PROBE = ["trmv-refactor", "rename", "--file", "pkg/kinds.py", "--symbol", "DriftKind['edit_model']", "--new-name",
         "edit_master"]


def _record(root: Path, transcript: Path) -> list[str]:
    """A basedpyright session over the contract fixture, recorded; the methods it called, in order."""
    use = root / U
    request = ExportRequest(names=["Kid", "Base"], files=[use])
    with RecordingLanguageServer(LanguageServer(root), transcript, checker="basedpyright", workspace=root) as server:
        for rel in FILES:
            server.open(root / rel, read(root / rel))
        server.export(request)
        server.change(use, "# changed\n" + read(use))
        server.export(request)
        server.definition(use, read(use).index("Kid()") + 10)
        server.diagnostics(root / "pkg/broken.py")
    return ["open"] * len(FILES) + ["export", "change", "export", "definition", "diagnostics"]


@pytest.fixture(scope="module")
def recorded(contract_root: Path, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Transcript, list[str]]:
    transcript = tmp_path_factory.mktemp("transcript") / "session.jsonl"
    methods = _record(contract_root, transcript)
    return contract_root, read_transcript(transcript), methods


def test_a_session_is_recorded_call_by_call(recorded: tuple[Path, Transcript, list[str]]) -> None:
    root, transcript, methods = recorded
    [session] = transcript.sessions
    assert Path(session.workspace) == root
    assert [c.method for c in session.calls] == methods
    assert all(c.error is None for c in session.calls)
    export, change = session.calls[len(FILES)], session.calls[len(FILES) + 1]
    assert change.args == {"path": str(root / U), "text": "# changed\n" + read(root / U)}
    assert OccurrenceIndex.model_validate(export.answer).occurrences
    assert ExportRequest.model_validate(export.args["request"]).names == ["Kid", "Base"]


def test_a_session_records_its_environment(recorded: tuple[Path, Transcript, list[str]]) -> None:
    root, transcript, _ = recorded
    env = transcript.sessions[0].environment
    assert env.interpreter == sys.executable
    assert env.sys_path == sys.path
    assert env.configs == {"pyproject.toml": hashlib.sha256((root / "pyproject.toml").read_bytes()).hexdigest()}
    assert env.checker == "basedpyright"
    assert (env.versions["trmv"], env.versions["basedpyright"]) == ("0.16.0", "1.40.2")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    assert env.revisions["repo"] == head.strip()
    assert isinstance(env.settings, dict)


PINS = {"ty": ("1.2.0", "dee82f0345a07ce404484ef0ef329e0c20c3c321"),
        "pyrefly": ("1.5.2", "0fab2def9d98eb5dd94cb9ae4efef59d3857024a")}


def test_a_core_session_records_the_core_s_version_and_revision(core: str, contract_root: Path, tmp_path: Path) -> None:
    transcript = tmp_path / "core.jsonl"
    inner = server_factory(core)(contract_root)
    with RecordingLanguageServer(inner, transcript, checker=core, workspace=contract_root) as server:
        server.open(contract_root / U, read(contract_root / U))
    env = read_transcript(transcript).sessions[0].environment
    assert (env.checker, env.versions[core], env.revisions[core]) == (core, *PINS[core])
    assert env.versions["trmv"] == "0.16.0"


def test_a_session_records_each_opened_file_s_last_text(recorded: tuple[Path, Transcript, list[str]]) -> None:
    root, transcript, _ = recorded
    opened = transcript.sessions[0].opened
    assert set(opened) == {str(root / rel) for rel in FILES}
    changed = "# changed\n" + read(root / U)
    assert opened[str(root / U)] == hashlib.sha256(changed.encode()).hexdigest()


def test_a_failed_call_is_recorded_with_its_error(contract_root: Path, tmp_path: Path) -> None:
    transcript = tmp_path / "t.jsonl"
    recording = RecordingLanguageServer(Failing(contract_root), transcript, checker="basedpyright",
                                        workspace=contract_root)
    with pytest.raises(LanguageServerError), recording as server:
        server.definition(contract_root / U, 0)
    [call] = read_transcript(transcript).sessions[0].calls
    assert call.error is not None
    assert (call.error.kind, call.error.message) == ("error", "boom")


def test_a_basedpyright_session_replays_to_the_same_answers(recorded: tuple[Path, Transcript, list[str]]) -> None:
    _, transcript, methods = recorded
    report = replay(transcript, server_factory("basedpyright"))
    assert (report.calls, report.order, report.diffs) == (len(methods), methods, [])


def test_replay_to_a_core_completes_every_call(core: str, recorded: tuple[Path, Transcript, list[str]]) -> None:
    _, transcript, methods = recorded
    report = replay(transcript, server_factory(core))
    assert (report.calls, report.order) == (len(methods), methods)
    assert all(d.method in ("open", "change", "export", "definition", "diagnostics") for d in report.diffs)


class Scripted:
    """A server answering each method from a fixed table, logging the calls it got."""

    def __init__(self, answers: dict[str, Any]) -> None:
        self.answers = answers
        self.log: list[str] = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None,
                 tb: TracebackType | None) -> None:
        return None

    def open(self, path: Path, text: str) -> None:
        self.log.append("open")

    def change(self, path: Path, text: str) -> None:
        self.log.append("change")

    def definition(self, path: Path, offset: int) -> list[Span]:
        self.log.append("definition")
        found = self.answers.get("definition")
        if isinstance(found, Exception):
            raise found
        return found or []

    def diagnostics(self, path: Path) -> list[Diagnostic]:
        self.log.append("diagnostics")
        return self.answers.get("diagnostics", [])

    def export(self, request: ExportRequest) -> OccurrenceIndex:
        self.log.append("export")
        return self.answers.get("export", OccurrenceIndex())


class Failing(Scripted):
    def __init__(self, _root: Path) -> None:
        super().__init__({"definition": LanguageServerError("boom", kind="error")})


def _env() -> Environment:
    return Environment(interpreter="python", sys_path=[], configs={}, checker="basedpyright", versions={}, revisions={})


def _index(root: Path, *starts: int) -> dict[str, Any]:
    occurrences = [{"span": {"path": str(root / U), "start": s, "end": s + 3}, "name": "Kid", "kind": "name",
                    "declarations": [{"span": {"path": str(root / M), "start": 146, "end": 151}}]} for s in starts]
    return OccurrenceIndex.model_validate({"occurrences": occurrences}).model_dump(mode="json")


def _transcript(root: Path, calls: list[Call]) -> Transcript:
    return Transcript(sessions=[Session(workspace=str(root), environment=_env(), calls=calls)])


def test_replay_diffs_an_answer_field_by_field(tmp_path: Path) -> None:
    root = tmp_path
    request = {"request": ExportRequest(names=["Kid"], files=[root / U]).model_dump(mode="json")}
    recorded = _transcript(root, [Call(method="open", args={"path": str(root / U), "text": "x"}),
                                  Call(method="export", args=request, answer=_index(root, 350))])
    moved = OccurrenceIndex.model_validate(_index(root, 351))
    report = replay(recorded, lambda _: Scripted({"export": moved}))
    assert report.diffs == [
        FieldDiff(session=0, call=1, method="export", field="occurrences[0].span.start", recorded=350, replayed=351),
        FieldDiff(session=0, call=1, method="export", field="occurrences[0].span.end", recorded=353, replayed=354),
    ]


def test_replay_reports_a_missing_element_once_at_its_path(tmp_path: Path) -> None:
    root = tmp_path
    request = {"request": ExportRequest(names=["Kid"], files=[root / U]).model_dump(mode="json")}
    recorded = _transcript(root, [Call(method="export", args=request, answer=_index(root, 105, 350))])
    report = replay(recorded, lambda _: Scripted({"export": OccurrenceIndex.model_validate(_index(root, 105))}))
    [diff] = report.diffs
    assert (diff.field, diff.replayed) == ("occurrences[1]", MISSING)
    assert diff.recorded == _index(root, 105, 350)["occurrences"][1]


def test_replay_records_a_failed_request_and_goes_on(tmp_path: Path) -> None:
    root = tmp_path
    span = [{"path": str(root / M), "start": 146, "end": 151}]
    recorded = _transcript(root, [Call(method="definition", args={"path": str(root / U), "offset": 350}, answer=span),
                                  Call(method="diagnostics", args={"path": str(root / U)}, answer=[])])
    server = Scripted({"definition": LanguageServerError("boom", kind="error")})
    report = replay(recorded, lambda _: server)
    assert report.diffs == [FieldDiff(session=0, call=0, method="definition", field=ERROR_FIELD, recorded=None,
                                      replayed="error: boom")]
    assert server.log == ["definition", "diagnostics"]


def test_a_probe_s_follow_up_requests_replay_in_their_recorded_order(project: Path, tmp_path: Path) -> None:
    transcript = tmp_path / "probe.jsonl"
    env = {**shim_env("basedpyright", record=transcript, base=plain_env()), "LA_CACHE_DIR": str(tmp_path / "cache")}
    done = subprocess.run([str(TRMV_BIN / PROBE[0]), *PROBE[1:]], cwd=project, env=env, capture_output=True,
                          text=True, check=False, timeout=300)
    assert done.returncode == 0, done.stdout + done.stderr
    assert transcript.is_file()
    recorded = read_transcript(transcript)
    methods = [c.method for s in recorded.sessions for c in s.calls]
    assert "change" in methods
    assert "diagnostics" in methods
    server = Scripted({})
    assert replay(recorded, lambda _: server).order == methods
    assert server.log == methods
    assert replay(recorded, server_factory("basedpyright")).diffs == []
