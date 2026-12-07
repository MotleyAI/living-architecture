"""Item 3's difference classes, each reproduced on a minimal fixture (`fixtures/classes`) with hand-written spans:
what each checker answers, and where runnable, the runtime fact that decides which answer a rename needs."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import read, server_factory
from corpus import CHECKERS, FIXTURES
from trmv.lang import ExportRequest, FactQuery, OccurrenceIndex

NAMES = ["model_name", "Storage", "parse"]
FILES = ["partial_kw.py", "type_comment.py", "overloads.py"]


class Answers:
    def __init__(self, root: Path, index: OccurrenceIndex, errors: list[tuple[str, int]]) -> None:
        self.root, self.index, self.errors = root, index, errors

    def declarations(self, file: str, start: int) -> list[tuple[str, int]]:
        [found] = [o for o in self.index.occurrences if o.span.path.name == file and o.span.start == start] or [None]
        return [] if found is None else [(d.span.path.name, d.span.start) for d in found.declarations]

    def occurs(self, file: str, start: int) -> bool:
        return any(o.span.path.name == file and o.span.start == start for o in self.index.occurrences)


@pytest.fixture(scope="module")
def answers(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Answers]:
    root = tmp_path_factory.mktemp("classes") / "classes"
    shutil.copytree(FIXTURES / "classes", root)
    pkg = root / "pkg"
    out: dict[str, Answers] = {}
    for checker in CHECKERS:
        with server_factory(checker)(root) as server:
            for path in sorted(pkg.glob("*.py")):
                server.open(path, read(path))
            type_var = read(pkg / "type_var.py").index("kind(**")
            index = server.export(ExportRequest(
                names=NAMES, files=[pkg / f for f in FILES],
                facts=[FactQuery(path=pkg / "fixtures_test.py", offset=86, kinds=("definition",)),
                       FactQuery(path=pkg / "type_var.py", offset=type_var, kinds=("definition",))]))
            errors = [(d.code, d.span.start) for d in server.diagnostics(pkg / "class_const.py") if d.severity == 1]
        out[checker] = Answers(root, index, errors)
    return out


def test_a_keyword_through_functools_partial(answers: dict[str, Answers]) -> None:
    """basedpyright right: the keyword binds `kwonly`'s parameter (the runtime test below)."""
    found = {c: answers[c].declarations("partial_kw.py", 116) for c in CHECKERS}
    assert found == {"basedpyright": [("partial_kw.py", 33)], "ty": [("functools.pyi", 12847)], "pyrefly": []}


def test_the_partial_keyword_binds_the_parameter_at_runtime(tmp_path: Path) -> None:
    script = (FIXTURES / "classes" / "pkg" / "partial_kw.py").read_text(encoding="utf-8")
    renamed = script.replace("model_name: str", "dataset_name: str").replace("return model_name", "return dataset_name")
    (tmp_path / "ok.py").write_text(script + "\nassert bound() == 'x'\n", encoding="utf-8")
    (tmp_path / "half.py").write_text(renamed + "\nbound()\n", encoding="utf-8")
    run = lambda name: subprocess.run([sys.executable, str(tmp_path / name)], capture_output=True, text=True)
    assert run("ok.py").returncode == 0
    assert "unexpected keyword argument 'model_name'" in run("half.py").stderr


def test_a_type_comment(answers: dict[str, Answers]) -> None:
    """basedpyright right: PEP 484 type comments are annotations; the cores do not read them."""
    assert {c: answers[c].occurs("type_comment.py", 81) for c in CHECKERS} == {
        "basedpyright": True, "ty": False, "pyrefly": False}


def test_an_unannotated_class_constant(answers: dict[str, Answers]) -> None:
    """Both defensible: basedpyright infers `K.FORMULA` as `Literal['formula']`, the cores as `str` (and report the
    call to a Literal parameter, which runs fine)."""
    assert {c: [code for code, _ in answers[c].errors] for c in CHECKERS} == {
        "basedpyright": [], "ty": ["invalid-argument-type"], "pyrefly": ["bad-argument-type"]}


def test_the_declarations_of_an_overloaded_function(answers: dict[str, Answers]) -> None:
    """basedpyright right for a rename: every declaration of the symbol. ty answers those reached so far, Pyrefly one."""
    every = [("overloads.py", 44), ("overloads.py", 84), ("overloads.py", 114)]
    assert answers["basedpyright"].declarations("overloads.py", 44) == every
    assert answers["ty"].declarations("overloads.py", 44) == every[:1]
    assert answers["ty"].declarations("overloads.py", 167) == every
    assert [answers["pyrefly"].declarations("overloads.py", s) for s in (44, 84, 167)] == [
        [every[0]], [every[1]], [every[2]]]


def test_a_pytest_fixture_parameter(answers: dict[str, Answers]) -> None:
    """Both defensible: the cores resolve a fixture parameter to the fixture pytest injects."""
    found = {c: [(s.path.name, s.start) for s in answers[c].index.answers[0].definition] for c in CHECKERS}
    assert found == {"basedpyright": [("fixtures_test.py", 86)], "ty": [("fixtures_test.py", 36)],
                     "pyrefly": [("fixtures_test.py", 36)]}


def test_a_type_of_type_var_parameter(answers: dict[str, Answers]) -> None:
    """ty adds the TypeVar's declaration to a `type[T]` parameter's definition; trmv then reads the dict keys of
    `kind(**{...})` as unrelated and reports no leftover. basedpyright right (the key names Model's parameter)."""
    found = {c: [(s.path.name, s.start) for s in answers[c].index.answers[1].definition] for c in CHECKERS}
    assert found == {"basedpyright": [("type_var.py", 165)], "ty": [("type_var.py", 50), ("type_var.py", 165)],
                     "pyrefly": [("type_var.py", 165)]}
