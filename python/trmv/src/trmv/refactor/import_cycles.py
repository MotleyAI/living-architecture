"""A move's new import cycles: the imports that run at load which a move adds, and whose target reaches their
importer."""

from __future__ import annotations

import ast
from collections import defaultdict
from collections.abc import Callable
from pathlib import PurePosixPath

from trmv.contract import message
from trmv.lang import ImportTimeEdge, SourceModule, import_time_edges
from trmv.refactor.move_project import MoveProject

# An edge as it compares across a move: importing file, the file it goes to, the imported name.
Identity = tuple[str, str, str | None]


def _edges(project: MoveProject) -> list[ImportTimeEdge]:
    root = project.root

    def parse(module: SourceModule) -> ast.Module | None:
        return project.snapshot.source(module.path.relative_to(root).as_posix()).tree

    modules = [SourceModule(module=project.dotted(rel), path=root / rel, is_package=PurePosixPath(rel).name == "__init__.py")
               for rel in project.files()]
    aliases = {name: root / rel for rel in project.files() for name in project.names(rel)[1:]}
    return import_time_edges(modules, parse, aliases)


def _rel(project: MoveProject, edge: ImportTimeEdge) -> tuple[str, str]:
    return edge.importer.relative_to(project.root).as_posix(), edge.target.relative_to(project.root).as_posix()


def _path(graph: dict[str, set[str]], start: str, goal: str) -> list[str] | None:
    """The shortest path from `start` to `goal`, by breadth-first search over neighbours in path order."""
    parent: dict[str, str | None] = {start: None}
    frontier = [start]
    while frontier and goal not in parent:
        found: list[str] = []
        for node in frontier:
            for nxt in sorted(graph.get(node, ())):
                if nxt not in parent:
                    parent[nxt] = node
                    found.append(nxt)
        frontier = found
    if goal not in parent:
        return None
    out: list[str] = []
    at: str | None = goal
    while at is not None:
        out.insert(0, at)
        at = parent[at]
    return out


def new_cycles(before: MoveProject, after: MoveProject, final: Callable[[str], str]) -> list[str]:
    """`refactor.import-cycle` for each import of `after` that `before`, its paths mapped through `final`, does not
    hold and whose target reaches its importer; sorted by path then line."""
    old: set[Identity] = set()
    for edge in _edges(before):
        importer, target = _rel(before, edge)
        old.add((final(importer), final(target), edge.name))
    graph: dict[str, set[str]] = defaultdict(set)
    added: dict[tuple[str, int, str, str | None], list[str]] = defaultdict(list)
    for edge in _edges(after):
        importer, target = _rel(after, edge)
        graph[importer].add(target)
        if (importer, target, edge.name) not in old:
            added[(importer, edge.line, edge.module, edge.name)].append(target)
    found: set[tuple[str, int, str]] = set()
    for (importer, line, _, _), targets in added.items():
        cycles = [[importer, *path] for target in targets if (path := _path(graph, target, importer)) is not None]
        if cycles:
            found.add((importer, line, " -> ".join(min(cycles, key=lambda c: (len(c), c)))))
    return [message("refactor.import-cycle", path=path, line=line, cycle=cycle) for path, line, cycle in sorted(found)]
