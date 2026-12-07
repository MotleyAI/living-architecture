"""`LanguageServer`'s contract on `fixtures/contract`, for basedpyright through trmv and for each core through its
sidecar: every method, every `Occurrence` and `PositionFacts` field, positions in UTF-16 with CRLF, lone CR and
astral characters, and paths with a space and non-ASCII characters. Expected spans are written by hand; declaration
and definition spans are pinned by start where a checker may extend them past the name."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import read, server_factory
from contract_cases import (
    BASE,
    CR,
    CRLF,
    FILES,
    MEMBERS,
    NAMES,
    OCCURRENCES,
    QUERIES,
    M,
    N,
    U,
    W,
    offset,
)
from pydantic import BaseModel
from recorder import LanguageServerLike
from sidecar import SidecarLanguageServer
from trmv.lang import (
    Diagnostic,
    ExportRequest,
    FactQuery,
    OccurrenceIndex,
    PositionFacts,
    Span,
)

FOLLOWED = {(M, 22): "builtins.pyi", (M, 59): "builtins.pyi", (M, 74): "builtins.pyi", (M, 152): (M, 6)}


def rel_start(root: Path, span: Span) -> tuple[str, int]:
    return span.path.relative_to(root).as_posix(), span.start


def rel_span(root: Path, span: Span) -> tuple[str, int, int]:
    return span.path.relative_to(root).as_posix(), span.start, span.end


class ContractRun(BaseModel):
    """One session's answers over the fixture as it is on disk."""

    root: Path
    index: OccurrenceIndex
    answers: dict[str, PositionFacts]
    definitions: dict[str, list[Span]]
    broken: list[Diagnostic]
    fixed: list[Diagnostic]


@pytest.fixture(scope="module")
def run(checker: str, contract_root: Path) -> ContractRun:
    root = contract_root
    queries = [FactQuery(path=root / rel, offset=offset(root, rel, needle, shift), kinds=kinds)
               for _, rel, needle, shift, kinds in QUERIES]
    with server_factory(checker)(root) as server:
        for rel in FILES:
            server.open(root / rel, read(root / rel))
        index = server.export(ExportRequest(names=NAMES, files=[root / rel for rel in FILES], facts=queries,
                                            members=MEMBERS))
        definitions = {
            "Kid": server.definition(root / U, offset(root, U, "Kid()")),
            "ITEM": server.definition(root / W, offset(root, W, "COPY = ITEM", 7)),
            "scale": server.definition(root / M, offset(root, M, "scale *")),
            "models": server.definition(root / U, offset(root, U, "models.build")),
        }
        broken = server.diagnostics(root / "pkg/broken.py")
        server.change(root / "pkg/broken.py", "value: int = 1\n")
        fixed = server.diagnostics(root / "pkg/broken.py")
    return ContractRun(root=root, index=index, answers={q[0]: a for q, a in zip(QUERIES, index.answers, strict=True)},
                       definitions=definitions, broken=broken, fixed=fixed)


def _occurrences(run: ContractRun) -> set[tuple[object, ...]]:
    r = run.root
    return {(*rel_span(r, o.span), o.name, o.kind, tuple(rel_start(r, d.span) for d in o.declarations),
             tuple(rel_span(r, b) for b in o.bindings), o.receiver) for o in run.index.occurrences}


def test_every_occurrence_with_its_declarations_bindings_and_receiver(run: ContractRun) -> None:
    assert _occurrences(run) == OCCURRENCES
    assert len(run.index.occurrences) == len(OCCURRENCES)


@pytest.mark.parametrize("rel", [CR, CRLF, W])
def test_positions_after_crlf_lone_cr_and_astral_characters(run: ContractRun, rel: str) -> None:
    assert {o for o in _occurrences(run) if o[0] == rel} == {o for o in OCCURRENCES if o[0] == rel}


def test_paths_with_a_space_and_non_ascii_characters_come_back_as_requested(run: ContractRun) -> None:
    paths = {o.span.path for o in run.index.occurrences} | {d.span.path for o in run.index.occurrences for d in o.declarations}
    assert paths <= {run.root / rel for rel in FILES}
    assert run.root / N in paths


def test_star_parameter_declarations_start_at_the_name(run: ContractRun) -> None:
    text = read(run.root / M)
    starts = {text[d.span.start:d.span.start + 6] for o in run.index.occurrences if o.name in ("args", "kwargs")
              for d in o.declarations}
    assert starts == {"args: ", "kwargs"}


def test_answers_come_in_request_order_with_the_kinds_asked(run: ContractRun) -> None:
    assert [(a.path.relative_to(run.root).as_posix(), a.offset, a.kinds) for a in run.index.answers] == [
        (rel, offset(run.root, rel, needle, shift), kinds) for _, rel, needle, shift, kinds in QUERIES]


def _facts(run: ContractRun, label: str) -> PositionFacts:
    return run.answers[label]


def test_a_typed_member_has_its_definition_and_no_verdicts(run: ContractRun) -> None:
    facts = _facts(run, "typed render")
    assert [rel_start(run.root, s) for s in facts.definition] == [(M, 39)]
    assert (facts.verdict, facts.access, facts.callee) == (None, None, None)
    assert (facts.ancestors, facts.members) == ((), ())


def test_keyword_signature_lists_the_names_each_alternative_binds(run: ContractRun) -> None:
    assert _facts(run, "typed render").signature == (("scale", "label"),)
    label = _facts(run, "typed label")
    assert label.signature == (("scale", "label"),)
    assert [rel_start(run.root, s) for s in label.definition] == [(M, 67)]
    assert _facts(run, "build call").signature == (("size",),)
    assert _facts(run, "Kid call").signature == ((),)


@pytest.mark.parametrize(("label", "verdict"), [("untyped render", "Unknown"), ("any render", "Any")])
def test_an_untyped_receiver_has_its_verdicts(run: ContractRun, label: str, verdict: str) -> None:
    facts = _facts(run, label)
    assert (facts.verdict, facts.access, facts.callee) == (verdict, verdict, verdict)
    assert facts.definition == ()


def test_a_variable_has_its_type_definition(run: ContractRun) -> None:
    facts = _facts(run, "kid")
    assert [rel_span(run.root, s) for s in facts.type_definition] == [(M, 146, 151)]
    assert facts.verdict is None


def test_a_class_lists_its_ancestors_in_mro_order(run: ContractRun) -> None:
    child = _facts(run, "Child")
    assert [rel_span(run.root, s) for s in child.ancestors[:1]] == [(M, 6, 10)]
    assert [s.path.name for s in child.ancestors[1:]] == ["builtins.pyi"]
    assert child.members == ()


def test_a_class_names_the_members_an_outside_ancestor_declares(run: ContractRun) -> None:
    bag = _facts(run, "Bag")
    assert bag.ancestors[0].path.name == "builtins.pyi"
    assert bag.ancestors[-1].path.name == "builtins.pyi"
    assert set(bag.members) == {"keys"}


def test_a_parameter_definition_starts_at_the_parameter(run: ContractRun) -> None:
    assert [rel_start(run.root, s) for s in _facts(run, "scale use").definition] == [(M, 52)]


def test_a_request_position_after_astral_characters(run: ContractRun) -> None:
    assert [rel_span(run.root, s) for s in _facts(run, "Base after astral").definition] == [(M, 6, 10)]


def test_the_export_follows_classes_and_functions_its_definitions_reach(run: ContractRun) -> None:
    followed = {(f.path.relative_to(run.root).as_posix(), f.offset): f for f in run.index.followed}
    assert set(followed) == set(FOLLOWED)
    for key, target in FOLLOWED.items():
        assert followed[key].kinds == ("definition",)
        found = followed[key].definition
        if isinstance(target, tuple):
            assert [rel_start(run.root, s) for s in found] == [target]
        else:
            assert [s.path.name for s in found] == [target]
            assert found[0].path.is_file()


def test_definition_requests(run: ContractRun) -> None:
    r = run.root
    assert [rel_span(r, s) for s in run.definitions["Kid"]] == [(M, 146, 151)]
    assert [rel_span(r, s) for s in run.definitions["ITEM"]] == [(W, 42, 46)]
    assert [rel_start(r, s) for s in run.definitions["scale"]] == [(M, 52)]
    assert [rel_start(r, s) for s in run.definitions["models"]] == [(M, 0)]


def test_diagnostics_of_one_file_as_its_current_text_stands(run: ContractRun) -> None:
    errors = [d for d in run.broken if d.severity == 1]
    assert [(d.span.path.name, d.span.start, d.span.end) for d in errors] == [("broken.py", 13, 27)]
    assert all(d.code and d.message for d in errors)
    assert [d for d in run.fixed if d.severity == 1] == []


def _session(checker: str, root: Path) -> LanguageServerLike:
    return server_factory(checker)(root)


def test_export_reads_the_opened_text_not_the_disk(checker: str, contract_root: Path) -> None:
    root, use = contract_root, contract_root / U
    with _session(checker, root) as server:
        for rel in FILES:
            server.open(root / rel, read(root / rel))
        server.change(use, "# in memory\n" + read(use))
        index = server.export(ExportRequest(names=["Kid"], files=[use]))
    assert sorted(o.span.start for o in index.occurrences) == [105 + 12, 350 + 12]


def test_opens_and_changes_apply_in_order(checker: str, contract_root: Path) -> None:
    root, use = contract_root, contract_root / U
    text = read(use)
    with _session(checker, root) as server:
        for rel in FILES:
            server.open(root / rel, read(root / rel))
        server.change(use, "#a\n" + text)
        server.change(use, "#abc\n" + text)
        server.open(use, "#abc\n" + text)
        first = server.export(ExportRequest(names=["Kid"], files=[use]))
        server.open(use, "#ab\n" + text)
        second = server.export(ExportRequest(names=["Kid"], files=[use]))
        found = server.definition(use, 350 + 4)
    assert sorted(o.span.start for o in first.occurrences) == [105 + 5, 350 + 5]
    assert sorted(o.span.start for o in second.occurrences) == [105 + 4, 350 + 4]
    assert [rel_span(root, s) for s in found] == [(M, 146, 151)]


def test_a_file_opened_but_not_on_disk_is_exported(checker: str, contract_root: Path) -> None:
    root, fresh = contract_root, contract_root / "pkg" / "fresh.py"
    with _session(checker, root) as server:
        for rel in FILES:
            server.open(root / rel, read(root / rel))
        server.open(fresh, "from pkg.models import Base\n\nx = Base()\n")
        index = server.export(ExportRequest(names=["Base"], files=[fresh]))
    assert not fresh.exists()
    assert sorted((o.span.start, o.kind, tuple(rel_start(root, d.span) for d in o.declarations))
                  for o in index.occurrences) == [(23, "import", BASE), (33, "name", BASE)]


def test_an_empty_export_answers_nothing(checker: str, contract_root: Path) -> None:
    with _session(checker, contract_root) as server:
        index = server.export(ExportRequest(names=[], files=[]))
    assert index == OccurrenceIndex()


VERSIONS = {"ty": ("1.2.0", "dee82f0345a07ce404484ef0ef329e0c20c3c321"),
            "pyrefly": ("1.5.2", "0fab2def9d98eb5dd94cb9ae4efef59d3857024a")}


def test_a_core_names_its_checker_version_and_revision(core: str, contract_root: Path) -> None:
    server_factory(core)
    with SidecarLanguageServer(contract_root, checker=core) as server:
        info = server.info
    version, revision = VERSIONS[core]
    assert info == {"checker": core, "version": version, "revision": revision}
