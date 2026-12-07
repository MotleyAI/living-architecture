"""Python units under a source root: dotted modules, packages (dirs with `__init__.py`) and import targets."""

from __future__ import annotations

import ast
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import TypeAlias

from pydantic import BaseModel, ConfigDict

_INIT_PY = "__init__.py"
_Aliases: TypeAlias = tuple[set[str], set[str]]


class SourceModule(BaseModel):
    """A source file as a dotted module (`is_package`: it is a package's `__init__.py`)."""

    module: str
    path: Path
    is_package: bool


def unit_exists(source_root: Path, dotted: str) -> bool:
    """A package directory or a module file named by the dotted path."""
    base = source_root / Path(*dotted.split("."))
    return (base / _INIT_PY).is_file() or base.with_suffix(".py").is_file()


def top_level_units(source_root: Path, root_packages: list[str]) -> set[str]:
    """Immediate children of every root package: subpackages and loose modules."""
    units: set[str] = set()
    for root_package in root_packages:
        module_root = ".".join(root_package.split("/"))
        for child in (source_root / root_package).iterdir():
            if child.name == "__pycache__":
                continue
            if child.is_dir() and (child / _INIT_PY).is_file():
                units.add(f"{module_root}.{child.name}")
            elif child.is_file() and child.suffix == ".py" and child.name != _INIT_PY:
                units.add(f"{module_root}.{child.stem}")
    return units


def source_modules(source_root: Path, root_packages: list[str]) -> list[SourceModule]:
    """Every module under the root packages in path order; each root's own `__init__.py` is exempt."""
    out: list[SourceModule] = []
    for root_package in root_packages:
        for py in sorted((source_root / root_package).rglob("*.py")):
            rel = py.relative_to(source_root)
            if "__pycache__" in rel.parts:
                continue
            parts = list(rel.with_suffix("").parts)
            is_package = parts[-1] == "__init__"
            if is_package:
                parts = parts[:-1]
            if parts == root_package.split("/"):
                continue
            out.append(SourceModule(module=".".join(parts), path=py, is_package=is_package))
    return out


def _args(args: ast.arguments) -> list[ast.arg]:
    params = [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
    return [a for a in params if a is not None]


def _header_parts(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda | ast.ClassDef) -> list[ast.AST]:
    """The parts of a nested scope evaluated in the enclosing scope."""
    if isinstance(node, ast.ClassDef):
        return [*node.decorator_list, *node.bases, *node.keywords]
    defaults: list[ast.AST] = [*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)]
    if isinstance(node, ast.Lambda):
        return defaults
    annotations = [a.annotation for a in _args(node.args) if a.annotation is not None]
    return [*node.decorator_list, *defaults, *annotations, *([node.returns] if node.returns else [])]


def _scope_nodes(body: list[ast.stmt]) -> Iterator[ast.AST]:
    """Nodes binding names in the scope owning `body`; comprehension targets are local to the comprehension."""
    stack: list[ast.AST] = list(body)
    while stack:
        node = stack.pop()
        yield node
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            stack.extend(_header_parts(node))
        elif isinstance(node, ast.comprehension):
            stack.extend([node.iter, *node.ifs])
        else:
            stack.extend(ast.iter_child_nodes(node))


def _bound_names(node: ast.AST) -> set[str]:
    """Names a non-import node binds in its scope."""
    if isinstance(node, ast.Name):
        return {node.id} if isinstance(node.ctx, (ast.Store, ast.Del)) else set()
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {node.name}
    if isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
        return {node.name} if node.name else set()
    if isinstance(node, ast.MatchMapping):
        return {node.rest} if node.rest else set()
    return set()


def _import_bindings(node: ast.Import, modules: set[str], rebound: set[str]) -> None:
    for a in node.names:
        if a.name == "typing":
            modules.add(a.asname or "typing")
        else:
            rebound.add(a.asname or a.name.split(".")[0])


def _import_from_bindings(node: ast.ImportFrom, flags: set[str], rebound: set[str]) -> None:
    from_typing = node.level == 0 and node.module == "typing"
    for a in node.names:
        if from_typing and a.name == "TYPE_CHECKING":
            flags.add(a.asname or "TYPE_CHECKING")
        else:
            rebound.add(a.asname or a.name)


def _scope_aliases(body: list[ast.stmt], outer: _Aliases, params: set[str], poisoned: set[str]) -> _Aliases:
    """(typing, typing.TYPE_CHECKING) aliases visible in a scope; any local binding shadows the outer ones."""
    modules: set[str] = set()
    flags: set[str] = set()
    other = set(params)
    for node in _scope_nodes(body):
        if isinstance(node, ast.Import):
            _import_bindings(node, modules, other)
        elif isinstance(node, ast.ImportFrom):
            _import_from_bindings(node, flags, other)
        else:
            other |= _bound_names(node)
    local = modules | flags | other
    return (
        ((outer[0] - local) | (modules - flags - other)) - poisoned,
        ((outer[1] - local) | (flags - modules - other)) - poisoned,
    )


def _is_type_checking_test(test: ast.expr, modules: set[str], flags: set[str]) -> bool:
    if isinstance(test, ast.Name):
        return test.id in flags
    return (
        isinstance(test, ast.Attribute)
        and test.attr == "TYPE_CHECKING"
        and isinstance(test.value, ast.Name)
        and test.value.id in modules
    )


def _import_from_base(node: ast.ImportFrom, module_parts: list[str], is_package: bool) -> str:
    if node.level == 0:
        return node.module or ""
    ctx = module_parts if is_package else module_parts[:-1]
    ctx = ctx[: len(ctx) - (node.level - 1)]
    return ".".join(ctx + ([node.module] if node.module else []))


def _stmt_import_targets(node: ast.AST, module_parts: list[str], is_package: bool) -> set[str]:
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}
    if isinstance(node, ast.ImportFrom):
        base = _import_from_base(node, module_parts, is_package)
        if not base:
            return set()
        return {base, *(f"{base}.{alias.name}" for alias in node.names)}
    return set()


def _is_main_test(test: ast.expr) -> bool:
    """`__name__ == "__main__"`, either way round."""
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq)):
        return False
    sides = [test.left, test.comparators[0]]
    return (any(isinstance(s, ast.Name) and s.id == "__name__" for s in sides)
            and any(isinstance(s, ast.Constant) and s.value == "__main__" for s in sides))


def _imports(tree: ast.Module, *, import_time: bool) -> Iterator[ast.Import | ast.ImportFrom]:
    """Runtime import statements; typing.TYPE_CHECKING-guarded bodies excluded. `import_time` also leaves out function
    bodies and `if __name__ == "__main__":` bodies.

    Guard names resolve lexically; a name declared `global`/`nonlocal` anywhere is never a guard.
    """
    poisoned = {n for node in ast.walk(tree) if isinstance(node, (ast.Global, ast.Nonlocal)) for n in node.names}
    root = _scope_aliases(tree.body, (set(), set()), set(), poisoned)
    # (node, aliases where it runs, aliases a function defined there closes over: class bodies are skipped)
    stack: list[tuple[ast.AST, _Aliases, _Aliases]] = [(n, root, root) for n in tree.body]
    while stack:
        node, here, closure = stack.pop()
        if isinstance(node, ast.If) and (_is_type_checking_test(node.test, *here)
                                         or (import_time and _is_main_test(node.test))):
            stack.extend((n, here, closure) for n in node.orelse)
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not import_time:
                inner = _scope_aliases(node.body, closure, {a.arg for a in _args(node.args)}, poisoned)
                stack.extend((n, inner, inner) for n in node.body)
        elif isinstance(node, ast.ClassDef):
            body_aliases = _scope_aliases(node.body, closure, set(), poisoned)
            stack.extend((n, body_aliases, closure) for n in node.body)
        else:
            stack.extend((n, here, closure) for n in ast.iter_child_nodes(node))


def import_targets(module: SourceModule) -> set[str]:
    """Absolute dotted targets of runtime imports; typing.TYPE_CHECKING-guarded bodies excluded."""
    tree = ast.parse(module.path.read_text(encoding="utf-8"))
    module_parts = module.module.split(".")
    return {t for node in _imports(tree, import_time=False)
            for t in _stmt_import_targets(node, module_parts, module.is_package)}


class ImportTimeEdge(BaseModel):
    """One file edge of an import that runs at load: `module` is the import's target module and `name` the name it
    imports (None for a plain `import`)."""

    model_config = ConfigDict(frozen=True)

    importer: Path
    target: Path
    module: str
    name: str | None
    line: int


def _parse(module: SourceModule) -> ast.Module | None:
    try:
        return ast.parse(module.path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError, RecursionError):
        return None


def _named_targets(node: ast.Import | ast.ImportFrom, module: SourceModule,
                   paths: dict[str, Path]) -> Iterator[tuple[str, str | None]]:
    """(target module, imported name) per name of the statement."""
    if isinstance(node, ast.Import):
        yield from ((alias.name, None) for alias in node.names)
        return
    base = _import_from_base(node, module.module.split("."), module.is_package)
    if not base:
        return
    for alias in node.names:
        sub = f"{base}.{alias.name}"
        yield (sub if alias.name != "*" and sub in paths else base), alias.name


def import_time_edges(modules: list[SourceModule],
                      parse: Callable[[SourceModule], ast.Module | None] = _parse,
                      aliases: Mapping[str, Path] | None = None) -> list[ImportTimeEdge]:
    """The file edges of `modules`' imports that run at load, among `modules` only: to each import's target and to the
    target's ancestor packages that are not the importer's own; `parse` gives a module's tree, None when it has none;
    `aliases` maps further module names to their files."""
    paths: dict[str, Path] = {}
    for m in modules:
        paths.setdefault(m.module, m.path)
    for name, path in (aliases or {}).items():
        paths.setdefault(name, path)
    out: set[ImportTimeEdge] = set()
    for module in modules:
        tree = parse(module)
        if tree is None:
            continue
        own = module.module.split(".")
        own_ancestors = {".".join(own[:k]) for k in range(1, len(own) + module.is_package)}
        for node in _imports(tree, import_time=True):
            for target, name in _named_targets(node, module, paths):
                parts = target.split(".")
                reached = [target, *(a for k in range(1, len(parts)) if (a := ".".join(parts[:k])) not in own_ancestors)]
                out.update(ImportTimeEdge(importer=module.path, target=paths[r], module=target, name=name,
                                          line=node.lineno) for r in reached if r in paths)
    return sorted(out, key=lambda e: (str(e.importer), e.line, str(e.target), e.name or ""))
