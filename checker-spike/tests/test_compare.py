"""The output comparer: exit, edits, written files, findings and checker diagnostics as separately normalized fields,
timing lines dropped, the run root normalized, checker-derived text a difference class of its own."""

from __future__ import annotations

from pathlib import Path

from compare import ROOT, CommandOutput, Difference, NormalDiagnostic, normalize
from compare import compare as diff
from trmv.lang import Diagnostic, Span

STDOUT = """Renaming <columns> to <fields>:


--- a/pkg/model.py
+++ b/pkg/model.py
@@ -1,3 +1,3 @@
 class Model:
     def __init__(self) -> None:
-        self.columns: list[str] = []
+        self.fields: list[str] = []

--- a/pkg/use.py
+++ b/pkg/use.py
@@ -1,2 +1,2 @@
-x = m.columns
+x = m.fields



DRY-RUN. 2 file(s) would change. Re-run with --apply.
"""
STDERR = """[resolve]
[references]
timing: load 0.25s
{root}/pkg/use.py:1: leftover: string mentions columns
timing: total 0.69s
"""
ROOT_A, ROOT_B = "/tmp/run-a/project", "/tmp/run-b/project"


def _diag(root: str, start: int, code: str = "reportAttributeAccessIssue", message: str = "no attribute") -> Diagnostic:
    return Diagnostic(span=Span(path=Path(root) / "pkg/use.py", start=start, end=start + 5), code=code, severity=1,
                      message=message)


def _output(root: str = ROOT_A, **changes: object) -> CommandOutput:
    base: dict[str, object] = {"root": root, "exit": 0, "stdout": STDOUT, "stderr": STDERR.format(root=root),
                               "files": {"pkg/model.py": "class Model: ...\n"}, "diagnostics": [_diag(root, 4)]}
    return CommandOutput.model_validate({**base, **changes})


def test_normalize_splits_the_fields() -> None:
    out = normalize(_output())
    assert out.exit == 0
    assert list(out.edits) == ["pkg/model.py", "pkg/use.py"]
    assert out.edits["pkg/use.py"].startswith("--- a/pkg/use.py\n+++ b/pkg/use.py\n@@")
    assert "+x = m.fields" in out.edits["pkg/use.py"]
    assert out.files == {"pkg/model.py": "class Model: ...\n"}
    assert out.findings == ["Renaming <columns> to <fields>:", "DRY-RUN. 2 file(s) would change. Re-run with --apply.",
                            "[resolve]", "[references]", f"{ROOT}/pkg/use.py:1: leftover: string mentions columns"]
    assert out.diagnostics == [NormalDiagnostic(path="pkg/use.py", start=4, end=9, severity=1,
                                                code="reportAttributeAccessIssue", message="no attribute")]


def test_timing_lines_and_the_run_root_never_differ() -> None:
    other = _output(ROOT_B, stderr=STDERR.format(root=ROOT_B).replace("0.25s", "9.99s").replace("0.69s", "12.00s"))
    assert diff(normalize(_output()), normalize(other)) == []


def test_a_different_exit_is_a_resolution_difference() -> None:
    assert diff(normalize(_output()), normalize(_output(exit=1))) == [
        Difference(field="exit", kind="resolution", a=0, b=1)]


def test_edits_differ_per_file() -> None:
    other = _output(stdout=STDOUT.replace("+x = m.fields", "+x = m.columns_x"))
    [found] = diff(normalize(_output()), normalize(other))
    assert (found.field, found.kind, found.key) == ("edits", "resolution", "pkg/use.py")


def test_written_files_differ_per_file() -> None:
    other = _output(files={"pkg/model.py": "class Model: ...\n", "pkg/use.py": "x = 1\n"})
    [found] = diff(normalize(_output()), normalize(other))
    assert (found.field, found.kind, found.key, found.a, found.b) == ("files", "resolution", "pkg/use.py", None, "x = 1\n")


def test_findings_differ_as_resolution() -> None:
    other = _output(stderr=STDERR.format(root=ROOT_A) + "pkg/use.py:2: leftover: comment mentions columns\n")
    [found] = diff(normalize(_output()), normalize(other))
    assert (found.field, found.kind) == ("findings", "resolution")


def test_diagnostics_differing_only_in_rule_or_wording_are_checker_text() -> None:
    other = _output(diagnostics=[_diag(ROOT_A, 4, code="missing-attribute", message="Object has no attribute")])
    [found] = diff(normalize(_output()), normalize(other))
    assert (found.field, found.kind) == ("diagnostics", "checker-text")


def test_diagnostics_differing_only_in_order_are_checker_text() -> None:
    a = _output(diagnostics=[_diag(ROOT_A, 4), _diag(ROOT_A, 20)])
    b = _output(diagnostics=[_diag(ROOT_A, 20), _diag(ROOT_A, 4)])
    [found] = diff(normalize(a), normalize(b))
    assert (found.field, found.kind) == ("diagnostics", "checker-text")


def test_diagnostics_at_other_spans_are_resolution() -> None:
    other = _output(diagnostics=[_diag(ROOT_A, 4), _diag(ROOT_A, 20)])
    [found] = diff(normalize(_output()), normalize(other))
    assert (found.field, found.kind) == ("diagnostics", "resolution")


def test_differences_come_in_field_order() -> None:
    other = _output(exit=1, files={}, diagnostics=[])
    assert [d.field for d in diff(normalize(_output()), normalize(other))] == ["exit", "files", "diagnostics"]
