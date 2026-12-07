"""Item 6, PyO3 module against sidecar: time and peak memory of handing over the DEV-1607 export. The map runs once
under the ty core, recorded; its largest export, with the texts opened before it, is then asked of each core through
each binding, each in a new process. Writes one JSON report; refuses a SLayer copy whose manifest hash differs.

Usage: binding_run.py [--slayer DIR] [--out FILE] [--runs N] [--only ty-sidecar ty-pyo3 ...] [--transcript FILE]
       (--transcript: a recorded map session to reuse instead of recording one)
"""

from __future__ import annotations

import json
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

from baseline_run import MAP
from corpus import RUST
from measure import isolated_env, measured_run, runner_args, write_report
from pyo3_server import PyO3LanguageServer
from recorder import read_transcript
from runs import run_command
from sidecar import SidecarLanguageServer
from trmv.lang import ExportRequest

BINDINGS = [f"{core}-{binding}" for core in ("ty", "pyrefly") for binding in ("sidecar", "pyo3")]
MATURIN = "maturin==1.16.0"


def unpack_modules(site: Path) -> None:
    """Both cores' PyO3 wheels, built and unpacked into `site`."""
    for core in ("ty", "pyrefly"):
        wheels = site.parent / f"wheels-{core}"
        subprocess.run(["uvx", MATURIN, "build", "--release", "-q", "-m", str(RUST / core / "module" / "Cargo.toml"),
                        "-o", str(wheels)], check=True, capture_output=True)
        with zipfile.ZipFile(next(wheels.glob("*.whl"))) as wheel:
            wheel.extractall(site)


def largest_export(transcript: Path) -> dict[str, Any]:
    """The recorded export with the most files: its workspace, the texts opened before it, and its request."""
    best: tuple[int, dict[str, Any]] | None = None
    for session in read_transcript(transcript).sessions:
        texts: dict[str, str] = {}
        for call in session.calls:
            if call.method in ("open", "change"):
                texts[call.args["path"]] = call.args["text"]
            elif call.method == "export" and call.error is None:
                size = len(call.args["request"]["files"])
                if best is None or size > best[0]:
                    best = (size, {"workspace": session.workspace, "texts": dict(texts),
                                   "request": call.args["request"]})
    if best is None:
        raise SystemExit(f"no export in {transcript}")
    return best[1]


def child(case_file: Path, binding: str) -> dict[str, Any]:
    """One export through `binding` in this process: the call's wall time, the time inside the core, the conversion
    to `OccurrenceIndex`, and the answer's size as compact JSON."""
    case = json.loads(case_file.read_text(encoding="utf-8"))
    core, kind = binding.split("-")
    workspace = Path(case["workspace"])
    server = (SidecarLanguageServer(workspace, checker=core) if kind == "sidecar"
              else PyO3LanguageServer(workspace, checker=core))
    request = ExportRequest.model_validate(case["request"])
    raw: dict[str, Any] = {}
    with server:
        for path, text in case["texts"].items():
            server.open(Path(path), text)
        call = server._call  # noqa: SLF001
        def timed(method: str, params: dict[str, Any]) -> Any:
            started = time.perf_counter()
            raw["answer"] = call(method, params)
            raw["call_s"] = time.perf_counter() - started
            return raw["answer"]
        server._call = timed  # type: ignore[method-assign]  # noqa: SLF001
        started = time.perf_counter()
        index = server.export(request)
        total = time.perf_counter() - started
    return {"call_s": round(raw["call_s"], 3), "core_s": round(server.core_seconds, 3),
            "handover_s": round(raw["call_s"] - server.core_seconds, 3),
            "convert_s": round(total - raw["call_s"], 3), "export_s": round(total, 3),
            "answer_mb": round(len(json.dumps(raw["answer"], separators=(",", ":"))) / 1e6, 1),
            "occurrences": len(index.occurrences), "facts": len(index.answers) + len(index.followed)}


def _median(rows: list[dict[str, Any]], key: str) -> float:
    return round(statistics.median(r[key] for r in rows), 3)


def main(argv: list[str] | None = None) -> int:
    if argv is None and len(sys.argv) > 1 and sys.argv[1] == "--child":
        print(json.dumps(child(Path(sys.argv[2]), sys.argv[3])))
        return 0
    args = runner_args(argv, __doc__)
    wanted = [b for b in BINDINGS if not args.only or b in args.only]
    with tempfile.TemporaryDirectory(prefix="binding-") as where:
        scratch = Path(where)
        transcript = args.transcript
        if transcript is None:
            recorded = run_command(["trmv-refactor", "rename-map", "--allow-blindspots", MAP], cwd=args.slayer,
                                   checker="ty", scratch=scratch)
            transcript = recorded.transcript
        case = largest_export(transcript)
        case_file = scratch / "case.json"
        case_file.write_text(json.dumps(case), encoding="utf-8")
        site = scratch / "site"
        unpack_modules(site)
        runs: dict[str, list[dict[str, Any]]] = {b: [] for b in wanted}
        for _ in range(args.runs):
            for binding in wanted:
                measured = measured_run([sys.executable, __file__, "--child", str(case_file), binding],
                                        cwd=Path(__file__).parent, env=isolated_env(PYTHONPATH=str(site)),
                                        keep_output=True)
                if measured.exit != 0:
                    raise SystemExit(f"{binding} failed:\n{measured.stderr[-3000:]}")
                row = json.loads(measured.stdout)
                row["peak_mb_by_role"] = {k: round(v, 1) for k, v in measured.memory.peak_by_role.items()}
                row["peak_total_mb"] = round(measured.memory.peak_total_mb, 1)
                row["loadavg_before"] = measured.before.loadavg[0]
                runs[binding].append(row)
    report: dict[str, Any] = {"export": {"files": len(case["request"]["files"]), "names": len(case["request"]["names"]),
                                         "facts_asked": len(case["request"]["facts"]), "opened": len(case["texts"])}}
    for binding, rows in runs.items():
        roles = sorted({k for r in rows for k in r["peak_mb_by_role"]})
        report[binding] = {
            "runs": len(rows),
            **{key: _median(rows, key) for key in ("export_s", "core_s", "handover_s", "convert_s")},
            "answer_mb": rows[0]["answer_mb"], "occurrences": rows[0]["occurrences"], "facts": rows[0]["facts"],
            "peak_mb_by_role": {k: round(statistics.median(r["peak_mb_by_role"].get(k, 0.0) for r in rows), 1)
                                for k in roles},
            "peak_total_mb": round(statistics.median(r["peak_total_mb"] for r in rows), 1),
            "all": rows}
    write_report(report, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
