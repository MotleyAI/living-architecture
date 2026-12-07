"""Item 3, the resolution differential: recorded basedpyright sessions and command outputs replayed on each core, every difference classified. Writes one JSON report; refuses a SLayer copy whose manifest hash differs.

Each run is recorded under basedpyright, its sessions replayed request for request to each core (field diffs), then run
end to end on each core (output diffs). Corpus: every Python-side `trmv-refactor` and `trmv-compliance --attr`
conformance case; SLayer: the DEV-1607 map and the nine sample renames.

Usage: differential_run.py [--slayer DIR] [--out FILE] [--part corpus|slayer ...] [--jobs N] [--only ID ...]
       [--cores ty|pyrefly ...]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import conformance_runner as runner
from checker_spike_hook import shim_env
from compare import CommandOutput, compare, normalize
from corpus import CORES, TRMV_BIN
from measure import RunnerArgs, runner_args
from recorder import read_transcript
from replay import replay
from runs import run_command
from sidecar import SidecarLanguageServer
from trmv.lang import Diagnostic

COMMANDS = ("trmv-refactor", "trmv-compliance")
MAP = "openspec/changes/dev-1607-rename-columns-to-fields-to-be-consistent-with/rename-map.yaml"
RENAMES = {
    "StorageBackend.validate_for_save": ("slayer/storage/base.py", "validate_before_save"),
    "SlayerModel.measures": ("slayer/core/models.py", "measures_x"),
    "SlayerModel.columns": ("slayer/core/models.py", "columns_x"),
    "SlayerModel.joins": ("slayer/core/models.py", "joins_x"),
    "ModelMeasure.formula": ("slayer/core/models.py", "formula_x"),
    "SlayerQuery.source_model": ("slayer/core/query.py", "source_model_x"),
    "ColumnRef.model": ("slayer/core/query.py", "model_x"),
    "StorageBackend.get_model": ("slayer/storage/base.py", "get_model_x"),
    "ModelDataset.model_name": ("slayer/ir/terms.py", "model_name_x"),
}
_INDEX = re.compile(r"\[\d+\]")


class Args(RunnerArgs):
    part: list[str]
    jobs: int


def corpus_runs() -> list[tuple[Path, runner.Variant, str]]:
    """The Python-side runs of every `trmv-refactor` and `trmv-compliance --attr` case."""
    out = []
    for case_dir, variant, run_id in runner.selected_runs(runner.package_cases("trmv")):
        case = runner.load_case(case_dir)
        if case["command"] not in COMMANDS or "typescript" in variant.fixture_languages:
            continue
        if case["command"] == "trmv-compliance" and "--attr" not in runner.case_args(case, variant):
            continue
        out.append((case_dir, variant, run_id))
    return out


def _diagnostics(transcript: Path) -> list[Diagnostic]:
    found: list[Diagnostic] = []
    for session in read_transcript(transcript).sessions:
        for call in session.calls:
            if call.method == "diagnostics" and call.answer:
                found += [Diagnostic.model_validate(d) for d in call.answer]
    return found


def _case_output(case_dir: Path, variant: runner.Variant, root: Path, checker: str) -> tuple[CommandOutput, Path]:
    """The case run once in `root` under the shim for `checker`, recorded; its output and transcript."""
    case = runner.load_case(case_dir)
    package = runner.package_of(case_dir)
    repo, env = runner.materialize(case_dir, case, root, variant)
    transcript = root / f"transcript-{checker}.jsonl"
    env = shim_env(checker, record=transcript, base=env)
    proc = runner._invoke(case, repo, root, env, variant, "python", package)  # noqa: SLF001
    files = {rel: (repo / rel).read_text(encoding="utf-8") if (repo / rel).is_file() else "<MISSING>\n"
             for rel in runner.case_files(case, variant)}
    output = CommandOutput(root=str(root), exit=proc.returncode, stdout=proc.stdout.decode("utf-8", "replace"),
                           stderr=proc.stderr.decode("utf-8", "replace"), files=files,
                           diagnostics=_diagnostics(transcript))
    return output, transcript


def _clear(root: Path) -> None:
    """Empties `root` for a fresh materialization, read-only files included."""
    for path in root.rglob("*"):
        if not path.is_symlink():
            path.chmod(0o755 if path.is_dir() else 0o644)
    shutil.rmtree(root)


def _pattern(field: str) -> str:
    return _INDEX.sub("[*]", field)


def _server(core: str):
    return lambda root: SidecarLanguageServer(root, checker=core)


def corpus_case(case_dir: Path, variant: runner.Variant, run_id: str, scratch: Path,
                cores: tuple[str, ...] = CORES) -> dict[str, Any]:
    """One case: basedpyright recorded, its sessions replayed to each core in a fresh copy, each core end to end."""
    base = Path(tempfile.mkdtemp(prefix="case-", dir=scratch))
    out: dict[str, Any] = {"id": run_id}
    try:
        root = base / "basedpyright"
        reference, transcript = _case_output(case_dir, variant, root, "basedpyright")
        recorded = read_transcript(transcript)
        if transcript.exists():
            shutil.copy(transcript, base / transcript.name)
        out["basedpyright"] = {"exit": reference.exit, "sessions": len(recorded.sessions),
                               "calls": sum(len(s.calls) for s in recorded.sessions)}
        for core in cores:
            entry: dict[str, Any] = {}
            if recorded.sessions:
                _clear(root)
                runner.materialize(case_dir, runner.load_case(case_dir), root, variant)
                report = replay(recorded, _server(core))
                entry["replay"] = {
                    "calls": report.calls,
                    "diffs": len(report.diffs),
                    "by_field": dict(Counter(f"{d.method} {_pattern(d.field)}" for d in report.diffs)),
                    "examples": [d.model_dump() for d in report.diffs[:20]],
                }
            output, _ = _case_output(case_dir, variant, base / core, core)
            differences = compare(normalize(reference), normalize(output))
            entry["output"] = [d.model_dump() for d in differences]
            out[core] = entry
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return out


def slayer_run(name: str, argv: list[str], slayer: Path, scratch: Path,
               cores: tuple[str, ...] = CORES) -> dict[str, Any]:
    """One SLayer command: basedpyright recorded and replayed to each core, each core end to end."""
    out: dict[str, Any] = {"id": name, "argv": argv}
    work = scratch / name
    reference = run_command(["trmv-refactor", *argv], cwd=slayer, checker="basedpyright", scratch=work)
    recorded = read_transcript(reference.transcript)
    reference_output = CommandOutput(root=str(slayer), exit=reference.exit, stdout=reference.stdout,
                                     stderr=reference.stderr, diagnostics=_diagnostics(reference.transcript))
    out["basedpyright"] = {"exit": reference.exit, "sessions": len(recorded.sessions),
                           "calls": sum(len(s.calls) for s in recorded.sessions)}
    for core in cores:
        report = replay(recorded, _server(core))
        run = run_command(["trmv-refactor", *argv], cwd=slayer, checker=core, scratch=work)
        output = CommandOutput(root=str(slayer), exit=run.exit, stdout=run.stdout, stderr=run.stderr,
                               diagnostics=_diagnostics(run.transcript))
        out[core] = {
            "replay": {"calls": report.calls, "diffs": len(report.diffs),
                       "by_field": dict(Counter(f"{d.method} {_pattern(d.field)}" for d in report.diffs)),
                       "examples": [d.model_dump() for d in report.diffs[:50]]},
            "output": [d.model_dump() for d in compare(normalize(reference_output), normalize(output))],
        }
    return out


def slayer_runs() -> dict[str, list[str]]:
    runs = {"dev-1607-map": ["rename-map", "--allow-blindspots", MAP]}
    for symbol, (path, new_name) in RENAMES.items():
        runs[symbol] = ["rename", "--file", path, "--symbol", symbol, "--new-name", new_name, "--allow-blindspots"]
    return runs


def _summary(results: list[dict[str, Any]], cores: tuple[str, ...]) -> dict[str, Any]:
    summary: dict[str, Any] = {"runs": len(results), "errors": sum("error" in r for r in results)}
    for core in cores:
        fields: Counter[str] = Counter()
        outputs: Counter[str] = Counter()
        same = 0
        for result in results:
            entry = result.get(core, {})
            fields.update(entry.get("replay", {}).get("by_field", {}))
            differences = entry.get("output", [])
            outputs.update(f"{d['field']} {d['kind']}" for d in differences)
            same += "output" in entry and not differences
        summary[core] = {"same_output": same, "output_differences": dict(outputs),
                         "replay_field_diffs": dict(fields.most_common())}
    return summary


def main(argv: list[str] | None = None) -> int:
    extra = argparse.ArgumentParser(add_help=False)
    extra.add_argument("--part", nargs="*", default=["corpus", "slayer"])
    extra.add_argument("--jobs", type=int, default=8)
    extra.add_argument("--cores", nargs="*", choices=CORES, default=list(CORES))
    known, rest = extra.parse_known_args(argv if argv is not None else sys.argv[1:])
    args = runner_args(rest, __doc__)
    cores = tuple(known.cores)
    report: dict[str, Any] = {"trmv": str(TRMV_BIN), "cores": list(cores)}
    with tempfile.TemporaryDirectory(prefix="differential-") as where:
        scratch = Path(where)
        if "corpus" in known.part:
            runs = [r for r in corpus_runs() if not args.only or r[2] in args.only or r[0].name in args.only]
            with ProcessPoolExecutor(max_workers=known.jobs) as pool:
                results = list(pool.map(corpus_case, *zip(*[(c, v, i, scratch, cores) for c, v, i in runs])))
            report["corpus"] = {"summary": _summary(results, cores), "cases": results}
        if "slayer" in known.part:
            results = [slayer_run(name, run_argv, args.slayer, scratch, cores)
                       for name, run_argv in slayer_runs().items() if not args.only or name in args.only]
            report["slayer"] = {"summary": _summary(results, cores), "runs": results}
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({part: report[part]["summary"] for part in ("corpus", "slayer") if part in report}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
