"""Binding parity: a core's PyO3 module and its sidecar give byte-equal canonical indexes, and equal definitions
and diagnostics, on the contract fixture."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from compare import canonical_index
from conftest import read, server_factory
from contract_cases import FILES, MEMBERS, NAMES, QUERIES, U, offset
from recorder import LanguageServerLike
from trmv.lang import ExportRequest, FactQuery


def _answers(factory: Callable[[Path], LanguageServerLike], root: Path) -> tuple[str, str, str]:
    facts = [FactQuery(path=root / rel, offset=offset(root, rel, needle, shift), kinds=kinds)
             for _, rel, needle, shift, kinds in QUERIES]
    with factory(root) as server:
        for rel in FILES:
            server.open(root / rel, read(root / rel))
        index = server.export(ExportRequest(names=NAMES, files=[root / rel for rel in FILES],
                                                             facts=facts, members=MEMBERS))
        found = server.definition(root / U, offset(root, U, "Kid()"))
        diagnostics = server.diagnostics(root / "pkg/broken.py")
    return (canonical_index(index), repr([s.model_dump(mode="json") for s in found]),
            repr([d.model_dump(mode="json") for d in diagnostics]))


def test_pyo3_and_sidecar_answer_byte_for_byte_alike(core: str, contract_root: Path,
                                                      core_modules: Callable[[str], None]) -> None:
    core_modules(core)
    sidecar = _answers(server_factory(core), contract_root)
    pyo3 = _answers(server_factory(core, binding="pyo3"), contract_root)
    assert pyo3 == sidecar
    assert '"occurrences":[{' in sidecar[0]


def test_the_canonical_index_ignores_order_only(contract_root: Path) -> None:
    with server_factory("basedpyright")(contract_root) as server:
        for rel in FILES:
            server.open(contract_root / rel, read(contract_root / rel))
        index = server.export(ExportRequest(names=NAMES, files=[contract_root / rel for rel in FILES]))
    shuffled = index.model_copy(update={"occurrences": list(reversed(index.occurrences)),
                                        "followed": list(reversed(index.followed))})
    assert canonical_index(shuffled) == canonical_index(index)
    moved = index.model_copy(update={"occurrences": [index.occurrences[0].model_copy(
        update={"span": index.occurrences[0].span.model_copy(update={"start": 0})}), *index.occurrences[1:]]})
    assert canonical_index(moved) != canonical_index(index)
    assert " " not in canonical_index(index).replace(str(contract_root), "")
