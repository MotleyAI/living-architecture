"""Checks the SLayer copy is the spike's: its manifest hash, its config converted to trmv 0.16.0's format, the
trmv 0.16.0 tools at their absolute path, and each sample rename target at its declaration. Prints one JSON report;
exits 0 iff all hold.

Usage: check_slayer.py [--slayer DIR]
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from pathlib import Path

import yaml
from corpus import SLAYER, TRMV_BIN, ManifestMismatch, check_manifest

TRMV_VERSION = "0.16.0"
FORMAT = "0.14.0"
MAP = "openspec/changes/dev-1607-rename-columns-to-fields-to-be-consistent-with/rename-map.yaml"
TARGETS = {
    "StorageBackend.validate_for_save": "slayer/storage/base.py",
    "SlayerModel.measures": "slayer/core/models.py",
    "SlayerModel.columns": "slayer/core/models.py",
    "SlayerModel.joins": "slayer/core/models.py",
    "ModelMeasure.formula": "slayer/core/models.py",
    "SlayerQuery.source_model": "slayer/core/query.py",
    "ColumnRef.model": "slayer/core/query.py",
    "StorageBackend.get_model": "slayer/storage/base.py",
    "ModelDataset.model_name": "slayer/ir/terms.py",
}


class Config(argparse.Namespace):
    slayer: Path


def declaration_line(path: Path, symbol: str) -> int | None:
    """The line declaring `Class.member` in `path`: a method, or an annotated or assigned class attribute."""
    cls_name, member = symbol.split(".")
    for node in ast.walk(ast.parse(path.read_bytes())):
        if not (isinstance(node, ast.ClassDef) and node.name == cls_name):
            continue
        for item in node.body:
            if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef) and item.name == member:
                return item.lineno
            if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name) and item.target.id == member:
                return item.lineno
            if isinstance(item, ast.Assign) and any(isinstance(t, ast.Name) and t.id == member for t in item.targets):
                return item.lineno
    return None


def check(slayer: Path) -> dict[str, object]:
    try:
        check_manifest(slayer)
        manifest = "ok"
    except ManifestMismatch as exc:
        manifest = str(exc)
    config = yaml.safe_load((slayer / "living-architecture.yaml").read_text(encoding="utf-8"))
    version = subprocess.run([str(TRMV_BIN / "python"), "-c",
                              "import importlib.metadata as m; print(m.version('type-rename-move'))"],
                             capture_output=True, text=True, check=False).stdout.strip()
    targets = {symbol: declaration_line(slayer / rel, symbol) for symbol, rel in TARGETS.items()}
    report: dict[str, object] = {
        "slayer": str(slayer), "manifest": manifest, "format": config.get("format"),
        "trmv": {"bin": str(TRMV_BIN), "version": version}, "map": (slayer / MAP).is_file(),
        "targets": {s: {"file": TARGETS[s], "line": line} for s, line in targets.items()},
    }
    report["ok"] = (manifest == "ok" and config.get("format") == FORMAT and version == TRMV_VERSION
                    and report["map"] is True and all(line is not None for line in targets.values()))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--slayer", type=Path, default=SLAYER)
    args = parser.parse_args(argv, namespace=Config())
    report = check(args.slayer.resolve())
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
