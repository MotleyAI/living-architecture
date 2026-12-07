"""Item 11, warm mode on the ty core: one long-lived sidecar over a scratch copy of the SLayer copy (its `.venv` still
the symlinked one, never written). Cold, warm and after-edit latency of one method rename's export, of the DEV-1607
map's largest export and of one definition; memory held while idle; the cost of telling the core about many changed
files at once; whether a disk change reaches the core without being told. Then, on a small project with its own venv,
what makes held state wrong. Writes one JSON report; refuses a SLayer copy whose manifest hash differs.

Usage: warm_run.py [--slayer DIR] [--out FILE] [--runs N] [--transcript FILE]
       (--transcript: a recorded map session to reuse; without it the map is recorded under the ty core first. The
       method rename of item 1 is always recorded.)
"""

from __future__ import annotations

import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from baseline_run import MAP, RUNS
from binding_run import largest_export
from corpus import py_files
from measure import runner_args, write_report
from runs import run_command
from sidecar import SidecarLanguageServer
from trmv.lang import ExportRequest

EDITED = "slayer/core/models.py"
EDIT = ("    measures: ", "    measures_x: ")
QUERY = ("slayer/ir/variables.py", "model.measures", len("model."))
FILE_COUNTS = (10, 100, None)
METHOD = RUNS["slayer-method"][1]


def _status_mb(pid: int, key: str) -> float:
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith(key + ":"):
            return round(int(line.split()[1]) / 1024, 1)
    return 0.0


def _timed(run: Callable[[], Any]) -> tuple[float, Any]:
    started = time.perf_counter()
    answer = run()
    return round(time.perf_counter() - started, 3), answer


def _export(server: SidecarLanguageServer, request: ExportRequest) -> dict[str, float]:
    """One export's wall time in trmv's client and the part spent inside the core."""
    total, _ = _timed(lambda: server.export(request))
    return {"total_s": total, "core_s": round(server.core_seconds, 3)}


def _no_venv_env() -> dict[str, str | None]:
    """Clears `VIRTUAL_ENV` and `CONDA_PREFIX` (ty would take them over the project's `.venv`); the old values."""
    return {k: os.environ.pop(k, None) for k in ("VIRTUAL_ENV", "CONDA_PREFIX")}


def _restore(saved: dict[str, str | None]) -> None:
    os.environ.update({k: v for k, v in saved.items() if v is not None})


def _request(case: dict[str, Any], copy: Path) -> ExportRequest:
    return ExportRequest.model_validate_json(json.dumps(case["request"]).replace(case["workspace"], str(copy)))


def slayer(cases: dict[str, dict[str, Any]], copy: Path, runs: int) -> dict[str, Any]:
    """The latencies and memory on one long-lived session over `copy`, for each recorded export (the map's largest,
    one method rename's). Nothing is opened but the edited file: as in a daemon, the core reads every other file from
    disk. The method rename is asked first, so its cold number is a fresh session's."""
    requests = {name: _request(case, copy) for name, case in sorted(cases.items(), key=lambda kv: kv[0] != "method")}
    request = requests["map"]
    out: dict[str, Any] = {}
    edited = copy / EDITED
    query_path = copy / QUERY[0]
    query_text = query_path.read_text(encoding="utf-8")
    query_offset = query_text.index(QUERY[1]) + QUERY[2]
    with SidecarLanguageServer(copy, checker="ty") as server:
        assert server._proc is not None  # noqa: SLF001
        pid = server._proc.pid  # noqa: SLF001
        exports: dict[str, Any] = {}
        for name, each in requests.items():
            exports[name] = {"files": len(each.files), "names": len(each.names), "facts": len(each.facts),
                             "cold": _export(server, each), "warm": [_export(server, each) for _ in range(runs)]}
        out["exports"] = exports
        out["peak_mb_after_cold"] = _status_mb(pid, "VmHWM")
        out["warm_definition_s"] = [_timed(lambda: server.definition(query_path, query_offset))[0]
                                    for _ in range(runs)]
        time.sleep(5)
        out["idle_mb"] = _status_mb(pid, "VmRSS")
        original = edited.read_text(encoding="utf-8")
        after_edit: dict[str, list[dict[str, float]]] = {name: [] for name in requests}
        after_edit_definition = []
        for i in range(runs):
            for name, each in requests.items():
                server.change(edited, original.replace(*EDIT, 1) if i % 2 == 0 else original)
                after_edit[name].append(_export(server, each))
            server.change(edited, original if i % 2 == 0 else original.replace(*EDIT, 1))
            after_edit_definition.append(_timed(lambda: server.definition(query_path, query_offset))[0])
        for name in requests:
            exports[name]["after_one_file_edit"] = after_edit[name]
        out["definition_after_one_file_edit_s"] = after_edit_definition
        server.change(edited, original)
        out["peak_mb"] = _status_mb(pid, "VmHWM")
        out["many_files"] = many_files(server, copy, request)
        out["unannounced_disk_change"] = unannounced(server, copy)
    return out


def many_files(server: SidecarLanguageServer, copy: Path, request: ExportRequest) -> list[dict[str, Any]]:
    """N files changed on disk at once (a comment line appended, as a branch switch would touch them), then `sync`,
    then the export again. The edited file, open in memory, is left alone."""
    candidates = [copy / rel for rel in py_files(copy) if rel != EDITED and not rel.startswith(".venv")]
    rows: list[dict[str, Any]] = []
    for count in FILE_COUNTS:
        chosen = candidates[:count] if count else candidates
        for path in chosen:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write("# touched\n")
        sync_s, answer = _timed(lambda: server._call("sync", {"changed": [str(p) for p in chosen]}))  # noqa: SLF001
        rows.append({"files": len(chosen), "sync_s": sync_s, "export_after": _export(server, request),
                     "answer": answer})
    rescan_s, answer = _timed(lambda: server._call("sync", {"rescan": True}))  # noqa: SLF001
    rows.append({"files": "rescan", "sync_s": rescan_s, "export_after": _export(server, request), "answer": answer})
    return rows


def unannounced(server: SidecarLanguageServer, copy: Path) -> dict[str, Any]:
    """A definition moved down two lines on disk without `sync`: whether the core still answers the old position."""
    target = copy / "slayer" / "core" / "warm_probe.py"
    user = copy / "slayer" / "core" / "warm_probe_use.py"
    target.write_text("def probe_old() -> int:\n    return 1\n", encoding="utf-8")
    user.write_text("from slayer.core.warm_probe import probe_old\n\nprobe_old()\n", encoding="utf-8")
    server._call("sync", {"created": [str(target), str(user)]})  # noqa: SLF001
    position = server._position(user, user.read_text(encoding="utf-8").rindex("probe_old"))  # noqa: SLF001

    def answer() -> list[str]:
        """The core's own answer, as `file:line:character`: the client's offsets would use its cached text."""
        found = server._call("definition", {"path": str(user), "position": position})  # noqa: SLF001
        return [f"{Path(d['path']).name}:{d['range']['start']['line']}:{d['range']['start']['character']}"
                for d in found]

    before = answer()
    target.write_text("\n\ndef probe_old() -> int:\n    return 1\n", encoding="utf-8")
    unannounced_answer = answer()
    server._call("sync", {"changed": [str(target)]})  # noqa: SLF001
    announced = answer()
    return {"declaration_start_before": before, "after_disk_edit_without_sync": unannounced_answer,
            "after_sync": announced, "stale_without_sync": unannounced_answer == before}


PROJECT = '[project]\nname = "warm"\nversion = "0"\nrequires-python = ">=3.12"\n'
USE = "import warm_dep\n\nx: str = warm_dep.VALUE\n"


def _venv(where: Path, python: str) -> Path:
    subprocess.run(["uv", "venv", "-q", "-p", python, str(where)], check=True)
    return next((where / "lib").glob("python3*/site-packages"))


def _messages(server: SidecarLanguageServer, path: Path) -> list[str]:
    return [d.message.splitlines()[0] for d in server.diagnostics(path)]


def staleness() -> dict[str, Any]:
    """What each environment change does to a held session: the diagnostics of `use.py` before, after the change
    unannounced, after `sync` of the changed path, and after a rescan."""
    out: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="warm-stale-") as where:
        root = Path(where) / "project"
        root.mkdir()
        (root / "pyproject.toml").write_text(PROJECT, encoding="utf-8")
        use = root / "use.py"
        use.write_text(USE, encoding="utf-8")
        site = _venv(root / ".venv", "3.12")
        with SidecarLanguageServer(root, checker="ty") as server:
            server.open(use, USE)
            steps: dict[str, Any] = {"before": _messages(server, use)}
            (site / "warm_dep.py").write_text("VALUE = 1\n", encoding="utf-8")
            steps["unannounced"] = _messages(server, use)
            server._call("sync", {"created": [str(site / "warm_dep.py")]})  # noqa: SLF001
            steps["after_sync"] = _messages(server, use)
            out["package installed"] = steps

            steps = {"before": _messages(server, use)}
            (site / "warm_dep.py").write_text('VALUE = "s"\n', encoding="utf-8")
            steps["unannounced"] = _messages(server, use)
            server._call("sync", {"changed": [str(site / "warm_dep.py")]})  # noqa: SLF001
            steps["after_sync"] = _messages(server, use)
            out["installed package changed"] = steps

            gated = "import sys\nif sys.version_info >= (3, 12):\n    y: int = ''\n"
            server.change(use, USE + gated)
            steps = {"before": _messages(server, use)}
            (root / "pyproject.toml").write_text(PROJECT + '\n[tool.ty.environment]\npython-version = "3.11"\n',
                                                 encoding="utf-8")
            steps["unannounced"] = _messages(server, use)
            steps["sync_answer"] = server._call("sync", {"changed": [str(root / "pyproject.toml")]})  # noqa: SLF001
            steps["after_sync"] = _messages(server, use)
            out["config changed (python-version 3.11)"] = steps

            server.change(use, USE)
            steps = {"before": _messages(server, use)}
            shutil.rmtree(root / ".venv")
            new_site = _venv(root / ".venv", "3.13")
            (new_site / "warm_dep.py").write_text("VALUE = b''\n", encoding="utf-8")
            steps["unannounced"] = _messages(server, use)
            steps["sync_answer"] = server._call("sync", {"rescan": True})  # noqa: SLF001
            steps["after_rescan"] = _messages(server, use)
            out["interpreter recreated (3.13, VALUE now bytes)"] = steps
    return out


def main(argv: list[str] | None = None) -> int:
    args = runner_args(argv, __doc__)
    saved = _no_venv_env()
    try:
        with tempfile.TemporaryDirectory(prefix="warm-") as where:
            scratch = Path(where)
            transcript = args.transcript
            if transcript is None:
                transcript = run_command(["trmv-refactor", "rename-map", "--allow-blindspots", MAP], cwd=args.slayer,
                                         checker="ty", scratch=scratch).transcript
            method = run_command(["trmv-refactor", *METHOD], cwd=args.slayer, checker="ty", scratch=scratch).transcript
            cases = {"map": largest_export(transcript), "method": largest_export(method)}
            copy = scratch / "slayer"
            shutil.copytree(args.slayer, copy, symlinks=True, ignore=shutil.ignore_patterns(".git"))
            report: dict[str, Any] = {"slayer": slayer(cases, copy, args.runs), "staleness": staleness()}
    finally:
        _restore(saved)
    for key in ("warm_definition_s", "definition_after_one_file_edit_s"):
        report["slayer"][f"{key}_median"] = statistics.median(report["slayer"][key])
    for entry in report["slayer"]["exports"].values():
        for key in ("warm", "after_one_file_edit"):
            entry[f"{key}_median"] = {f: statistics.median(r[f] for r in entry[key]) for f in ("total_s", "core_s")}
    write_report(report, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
