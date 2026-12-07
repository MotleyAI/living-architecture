# DEV-2584 item 2: trmv's checker contract mapped onto ty (dee82f0)

Pinned source: ruff `dee82f0345a07ce404484ef0ef329e0c20c3c321` (ty 1.2.0's submodule, committed 2026-12-05), checkout
`~/.cargo/git/checkouts/ruff-b18f69e2b025fac7/dee82f0/`. All paths below are relative to its `crates/`.
Probes ran ty 1.2.0 (`tools/bin/ty`) over a scratch fixture (see "Probes run").

Legend for the status column:
- **direct**: one public call answers it.
- **compose**: no single call, but the core can build it from public items in a few dozen lines.
- **partial**: public items answer part of it. The rest needs a patch, or an approximation that can diverge.
- **missing**: not reachable from outside ty's crates. A checker patch is needed.

How visibility works here: `pub` items are usable only if their module path is reachable from outside the crate.
Many ty types are `pub struct` / `pub enum` declared in private modules and re-exported `pub(crate)`. Examples are
`ClassLiteral`, `Signature`, `CallableType` and `MatchedArgument`. A caller outside the crate cannot name these types,
but it can still hold their values, read their `pub` fields and call their `pub` methods. Their `pub(crate)` methods
stay out of reach. "Reachable" below means callable from a separate crate that depends on the git revision.

Common plumbing used by every row: `db: ty_project::ProjectDatabase`. Get the file with
`file = ruff_db::files::system_path_to_file(&db, path)` (ruff_db/src/files.rs:37) and the program file with
`pf = ty_python_semantic::Db::program_file(&db, file)` (ty_python_semantic/src/db.rs:14). Then build
`model = ty_python_semantic::SemanticModel::new(&db, pf)` (ty_python_semantic/src/semantic_model.rs:58). Load the
AST with `ruff_db::parsed::parsed_module(&db, pf.python_file(&db)).load(&db)`. Offsets are UTF-8 `TextSize`. Convert
LSP UTF-16 positions with `ruff_source_file::LineIndex::offset(.., PositionEncoding::Utf16)`
(ruff_source_file/src/line_index.rs:465, :732) and `ruff_db::source::line_index`.

## 1. The table

### 1.1 `Occurrence`

| Field | ty API at dee82f0 | Visibility | How it is called / what is missing | Status |
|---|---|---|---|---|
| `span`: every occurrence of a name in a requested file | There is no "occurrences of names" API. Two options. (a) Walk the syntax: `ruff_python_ast::visitor::source_order::SourceOrderVisitor::visit_identifier` (ruff_python_ast/src/visitor/source_order.rs:13, :183) over `parsed_module(..).load(..).syntax()`, plus string annotations through `SemanticModel::enter_string_annotation` (semantic_model.rs:570). It returns a sub-AST whose ranges are file-absolute: `GotoTarget::range` returns `subrange` (ty_ide/src/goto.rs:1387). (b) Ask the checker per symbol: `ty_ide::find_references(db, pf, offset, include_declaration) -> Option<Vec<ReferenceTarget>>` (ty_ide/src/find_references.rs:14). It searches every project file, and `ReferenceTarget` (ty_ide/src/lib.rs:196) carries the range and a `Read`/`Write`/`Other` kind. | (a) all `pub`, on crates.io. (b) `pub`, ty_ide is git-only. | Use (a). trmv's contract is "every identifier spelling one of N names in these files, each resolved", which is what the basedpyright exporter does (`visitName` + `visitString`). (b) resolves one symbol across the project, so it answers a different question. It is useful for refs, not for the export. | compose |
| `kind`: name, member, keyword, import, alias, module | Classified from the ruff AST parent of each `Identifier`. `ExprName`, and the names of `def`, `class` and parameters → name. `ExprAttribute.attr` → member. `Keyword.arg` in a call or class header → keyword. `Alias.name` under `StmtImportFrom` → import. `Alias.asname` → alias. The dotted `StmtImportFrom.module` and `StmtImport` `Alias.name` are split into components → module. ty does the same split in `GotoTarget::ImportModuleComponent` (goto.rs:69, `pub(crate)`). | ruff_python_ast is `pub`, on crates.io | Pure syntax, mirroring `kind()` in pyright_export.cjs:247. Names inside f-strings are real `ExprName` nodes in ruff, so they get `name`, as in pyright. | compose |
| `kind`: forward-reference | `SemanticModel::enter_string_annotation(&ExprStringLiteral) -> Option<(Parsed<ModExpression>, SemanticModel)>` (semantic_model.rs:570). It returns `None` when inference did not treat the string as an annotation. | `pub` | Walk the sub-AST's `ExprName` nodes. Their definitions go through the sub-model. Pyright tags every name under a `StringList` as forward-reference. ty only parses strings that inference treats as annotations, so a string pyright parses and ty does not gets no occurrence. That difference is **uncertain** and needs a corpus check. | compose |
| `kind`: all-entry | `ty_python_core::static_dunder_all::static_dunder_all(db, pf) -> Option<Box<[Name]>>` (ty_python_core/src/static_dunder_all.rs:46) returns names only, not string nodes. | `pub` | The string spans come from syntax: the literals of `__all__ = [...]`, `+=` and `.extend`. trmv already has this logic. Declarations as in the declarations row (module-global lookup). Probe: `textDocument/definition` on an `__all__` string returns nothing, so the core must do the module lookup itself. | compose |
| `declarations`: what `definition` gives, the name span | `ty_ide::goto_definition(db, pf, offset) -> Option<RangedValue<NavigationTargets>>` (ty_ide/src/goto_definition.rs:15). Each `NavigationTarget::focus_range()` is the name span (ty_ide/src/lib.rs:129, :157). For an all-entry, use `SemanticModel::definitions_for_module_global(module, name)` (semantic_model.rs:484), or `ty_python_semantic::definitions_for_name(model, name, node, ImportAliasResolution::ResolveAliases)` (types/ide_support.rs:83), then `ResolvedDefinition::focus_range(db)` (types/definition_resolution.rs:56). | `pub`; ty_ide is git-only | Probe results: a callee class `Base(3, ..)` gives the class only, not `__init__`, which matches pyright. A keyword gives the parameter. An `as` alias chain gives the final class. A `pkg.base.Base` attribute and a `"Base"` forward reference both work. Unannotated or `Any` receivers give `[]`. Divergence: on the `base` in `from pkg import base as b`, ty goes to `pkg/__init__.py:1:6`. That is the implicit submodule binding created by `from pkg.base import ...` in the package `__init__`, not the module `pkg/base.py` pyright gives. `goto_definition` also maps stub declarations to their sources (`StubMapper`). `ty_ide::goto_declaration` (goto_declaration.rs:14) keeps the stub. Which one matches `DefinitionFilter.All` needs corpus parity. **uncertain** | direct (probe) |
| `bindings`: the `from M import X [as Y]` bindings passed through, in order | There is no public chain. `ImportAliasResolution` has only `ResolveAliases` (resolve to the end) and `PreserveAliases` (stop at an `as`) (definition_resolution.rs:33). The recursive walk `resolve_definition_recursive` is private (definition_resolution.rs:616), and `resolve_definition` (:590) is `pub(crate)`. The chain can be composed from public items. Get the reaching definitions of the name with `SemanticModel::reaching_definitions(&ExprName)` (semantic_model.rs:445, flow-sensitive). For pyright's flow-insensitive set, use `ty_python_core::{semantic_index, place_table, use_def_map}` (ty_python_core/src/lib.rs:81, :95, :108), then `PlaceTable::symbol_id` (place.rs:297) and `UseDefMap::reachable_symbol_bindings` (use_def.rs:1523). Then, for each `Definition::kind(db)` that is `DefinitionKind::ImportFrom(k)` (definition.rs:930, :1403): record the `k.alias(&module)` span (`asname`, else `name`), resolve the module with `ty_module_resolver::resolve_module_for_import_from` (ty_module_resolver/src/lib.rs:13), and look up `alias.name` again through `definitions_for_module_global` (or `global_scope` + `place_table` + `use_def_map`). Repeat until the definition is not an import. | all `pub`; ty_python_core and ty_module_resolver are on crates.io | About 60 lines in the core, mirroring `bindings()` in pyright_export.cjs:310 (from-imports only, breadth-first, deduplicated). Star imports (`DefinitionKind::StarImport`) need the symbol name passed down, as ty's private walk does. | compose |
| `receiver`: Unknown / Any / Never verdict of a member's receiver | `HasType::inferred_type(&model)` on `attribute.value` (semantic_model.rs:974, impls :998–:1110). Match the returned `ty_python_semantic::types::Type` (types.rs:2172): `Type::Dynamic(DynamicType::Any)` → Any; `Type::is_unknown()` (types.rs:2691, `pub`) → Unknown; `Type::Never` → Never (the `is_never` helper at types.rs:2704 is `pub(crate)`, but the variant can be matched). For a union, check each element of `Type::as_union()` (types.rs:3437) through `UnionType::elements(db)` (types/set_theoretic.rs:27). | `pub` (Type, DynamicType and UnionType are re-exported) | `access()` from pyright_export.cjs:183 ports directly: hover the receiver name for a name or attribute receiver, otherwise the member, with the "declared member is itself untyped" exception. One decision is needed with no pyright counterpart: `DynamicType::Todo` (ty's not-yet-implemented types, which display as `@Todo`) and `UnspecializedTypeVar` / `InvalidConcatenateUnknown` (types.rs:12321). Probe: hover shows `Unknown` for an unannotated parameter, `Any` for `y: Any` and `Never` for a `NoReturn` call result. | compose (probe) |

### 1.2 `PositionFacts`

| Field | ty API at dee82f0 | Visibility | How it is called / what is missing | Status |
|---|---|---|---|---|
| `definition` | `ty_ide::goto_definition` (goto_definition.rs:15), as in the declarations row | `pub`, git-only | Same caveats: stubs mapped to sources, and the package `__init__` submodule binding. | direct (probe) |
| `type_definition` | `ty_ide::goto_type_definition(db, pf, offset)` (ty_ide/src/goto_type_definition.rs:9). Underneath it calls `Type::navigation_targets` through the `HasNavigationTargets` trait (ty_ide/src/lib.rs:218). | `pub`, git-only | Probe: `obj` → `Base`, `kid` → `Child`. A builtins target lands in `~/.cache/ty/vendored/typeshed/<hash>/stdlib/builtins.pyi`. Typeshed is vendored inside the binary, and `ty_ide::cached_vendored_path` (lib.rs:362) writes it to disk. A linked core must do the same so that `Span.path` is a real file. | direct (probe) |
| `verdict`: hover type is Unknown/Any/Never | `ty_ide::hover(db, pf, offset) -> Option<RangedValue<Hover>>` (ty_ide/src/hover.rs:21). Iterate `HoverContent::Type { ty, .. }` (hover.rs:377), then apply the receiver row's verdict match. Alternatively, call `HasType::inferred_type` on the covering node (`ruff_python_ast::find_node::covering_node`, find_node.rs:14). | `pub` | Hover returns `HoverContent::Signature(String)` for some callables. For those, use `HasType`. The text check against `NoReturn` in pyright_export.cjs:162 is unnecessary because the type is matched directly. Pyright's hover-text parser treats any member of a top-level union as the verdict. Mirror that with `as_union().elements`. | compose (probe) |
| `access`: receiver verdict of a member name | Same as the `receiver` row | `pub` | Node at the offset: `covering_node` → `ExprAttribute` whose `attr` range starts at the offset. | compose |
| `ancestors`: MRO order, each class by its name span, including classes outside the project | The MRO walk is not reachable. `ClassLiteral::iter_mro` (types/class.rs:771) is `pub(crate)`, and `ClassLiteral` itself is re-exported `pub(crate)` (types.rs:121). Public pieces: `ty_python_semantic::type_hierarchy_supertypes(db, env, ty)` (types/ide_support.rs:1888) and `ty_ide::type_hierarchy_supertypes` (ty_ide/src/type_hierarchy.rs:48) give the **direct** bases only, each as `TypeHierarchyClass { file, selection_range }` (ide_support.rs:1854), with `selection_range` being the name span. The input `ty` is `HasType::inferred_type` of the `StmtClassDef` (semantic_model.rs:1120). Probe: `Child(Base, dict[str, int])` → `Base` (base.py) and `dict` (builtins.pyi:3101). `reveal_type(Child.__mro__)` is `tuple[type, ...]`, so a text probe cannot get the MRO. | `pub` | **partial.** The core can run C3 over recursive direct supertypes. That diverges where ty's MRO does: dynamic classes, `Generic`/`Protocol` entries, `NamedTuple`/`TypedDict` synthesized bases, and MRO errors. The exact MRO needs a patch making `iter_mro` (or an IDE wrapper returning `TypeHierarchyClass` per MRO entry) `pub`. | partial |
| `members`: which requested names a class outside the project declares | There is no public member table for a class. `ClassLiteral::own_class_member` / `class_member` are `pub(super)` / `pub(crate)` (class.rs:819; class/static_literal.rs:1528, :1690). Composable through the semantic index. For each MRO class from the previous row, find its `StmtClassDef` by `selection_range` in its file (`covering_node`). Then `semantic_index(db, pf).node_scope(NodeWithScopeRef::Class(..))` (ty_python_core/src/lib.rs:832; scope.rs:286) → `place_table(..).symbol_id(name)` plus a non-empty `reachable_symbol_bindings` / `reachable_symbol_declarations`. Instance attributes assigned in methods come from `ty_python_core::attribute_scopes` (lib.rs:187). "Outside the project": `ty_module_resolver::file_to_module(db, file)?.search_path(db)` (module.rs:105) with `SearchPath::is_first_party()` (path.rs:717), or the file is vendored (`FilePath::is_vendored_path`). | `pub` | Pyright reads `ClassType.shared.fields`, the class symbol table, which this reproduces. The answer is only as exact as the MRO row. | compose |
| `signature`: per callable alternative, the names it binds by keyword | `ty_python_semantic::types::ide_support::call_signature_details(model, &ExprCall) -> Vec<CallSignatureDetails>` (ide_support.rs:1142, type at :954). It returns one entry per flattened binding: union members × overloads, with constructors and `__call__` upcast through `try_upcast_to_callable`. Each `CallSignatureParameter` (ide_support.rs:979) has `name`, `is_positional_only`, `is_variadic` and `is_keyword_variadic`. Keyword-bindable means none of the three flags is set, which equals pyright's `category 0 && kind ∈ {Standard, Keyword}`. `ty_ide::signature_help` (signature_help.rs:79) is the same data, keyed by a cursor. | `pub` (`types::ide_support` is `pub mod`, types.rs:156) | Probe (signatureHelp): `over(..)` → 2 overloads. `fn(count=3)` with `fn: bound method | overloaded` → 3 alternatives. `Base(3, label=..)` → 1 (`__init__`). For `WithNew`, which has both `__new__(cls, a)` and `__init__(self, a, b=0)`, ty gives only `(a: int)` and reports `b=2` as `unknown-argument` against `WithNew.__new__`. Pyright's `createFunctionFromConstructor` may give a different set here. **Parity uncertain** for classes defining both `__new__` and `__init__`. | direct (probe) |
| `callee`: the callee's verdict | `HasType::inferred_type` on `call.func`, then the verdict match | `pub` | `callOf()` from pyright_export.cjs:197 is syntax. | compose |

### 1.3 `followed`

| Field | ty API at dee82f0 | Visibility | How it is called / what is missing | Status |
|---|---|---|---|---|
| `followed`: definitions of the bases, annotations, decorators and parameter annotations of classes and functions reached by a definition in user code | The walk is syntax: `follow`, `followClass` and `followFunction` in pyright_export.cjs:328–387, ported over the ruff AST (`StmtClassDef.arguments`, class-body `StmtAnnAssign.annotation`, `StmtFunctionDef.decorator_list`, `Parameter.annotation`, string annotations through `enter_string_annotation`). Each name gets a `ty_ide::goto_definition` call. "In user code": the pyright test `!isThirdPartyImport && !isTypeshedFile` maps to `SearchPath::is_first_party()` (ty_module_resolver/src/path.rs:717) or `Project::is_file_included(db, path)` (ty_project/src/lib.rs:389), not vendored. | `pub` | Memoize per position, as the exporter does. | compose |

### 1.4 Requests besides the export

| Field | ty API at dee82f0 | Visibility | How it is called / what is missing | Status |
|---|---|---|---|---|
| `definition` at a position | `ty_ide::goto_definition` | `pub`, git-only | As above. | direct |
| `diagnostics` of one file as its in-memory text stands | `ty_python_semantic::check_file(db, pf) -> Result<Box<[Diagnostic]>, Diagnostic>` (ty_python_semantic/src/lib.rs:245) runs regardless of open state. `ty_project::ProjectDatabase::check_file(file)` (ty_project/src/db.rs:275) applies `should_report_diagnostics` (ty_project/src/lib.rs:949) and returns **nothing** for a file that is not open in `CheckMode::OpenFiles`. Each `ruff_db::diagnostic::Diagnostic` gives `id()` (rule name), `severity()`, the primary span and `concise_message()`. ty_server's severity mapping (ty_server/src/server/api/diagnostics.rs:463–466: Hint→4, Info→3, Warning→2, Error/Fatal→1) is crate-private and must be copied. | `pub` | Probe: a pull for a non-open file (`mid.py`) returned `[]` even when an in-memory change to `base.py` broke it. Pull diagnostics also include `unused` hints at severity 4 with no `code`. Rule names are ty's (`invalid-argument-type`, ...), not pyright's. trmv compares errors as (code, start, end) before and after, so this is harmless. | direct (probe) |

### 1.5 In-memory texts and the three probes

| Field | ty API at dee82f0 | Visibility | How it is called / what is missing | Status |
|---|---|---|---|---|
| Open a file with text not on disk / change it / ask again | Overlay `System`: implement `ruff_db::system::System` (ruff_db/src/system.rs:52) over `OsSystem`, serving overlay texts from `read_to_string` and `path_metadata` (overlay revision). After each open or change, call `ruff_db::files::File::sync_path(&mut db, path)` (files.rs:458) or `ProjectDatabase::apply_changes(&[ChangeEvent::..])` (ty_project/src/db/changes.rs:97). Reach the overlay through `ProjectDatabase::system_mut()` (db.rs:298) plus `as_any_mut` downcast, which cancels other handles. Mark the file open with `Project::open_file(db, file)` (ty_project/src/lib.rs:604) or `set_open_files` (:674). ty_server's version is `LSPSystem` (ty_server/src/system.rs:72) with `Session::open_text_document` (session.rs:1365, :1405). Both are `pub(crate)` in a git-only crate, so the core re-implements about 150 lines. | `System`, `File::sync_path` and `apply_changes` are `pub` | Probe: opening `pkg/ghost.py`, which is not on disk, works for that file (definition and diagnostics answer). A second file importing it gets **`import-not-found`**. Cause: module resolution reads cached directory listings (`ruff_db::files::directory_listing`, files/directory.rs:94–133 → `System::read_directory`, system.rs:201), and `LSPSystem::read_directory` delegates to the OS (ty_server/src/system.rs:269). A linked core's overlay must also add overlay files to `read_directory` and re-sync the parent directory's `File`. That is enough on paper. **Uncertain** until the core is built. Changing existing files works (probes below). | compose (probe) |
| Literal probe: sentinel substitution; `reveal_type` operand; errors with severity 1–2 at the literal | Overlays plus `check_file`. `reveal_type` gives `revealed-type`, severity Info (3), range = the operand, message ``Revealed type: `Literal["__la_probe_sentinel__", "slow"]` ``. | `pub` | Probe: the operand range starts exactly at `reveal_type(` + 12, as `_reveal_anchors` expects. ty adds an **`undefined-reveal` warning (severity 2)** at the `reveal_type` name when it is not imported. It is a new severity 1–2 diagnostic each round, so the core or trmv must filter that rule. Before-and-after error sets compare cleanly after a revert. | direct (probe) |
| String-member probe: `(obj).NAME` text, then `definition` and `access` at NAME | Overlays plus `goto_definition` plus the access verdict | `pub` | Probe: `(obj).run` → `base.py:10:9`. | direct (probe) |
| Keyword-signature probe: renamed parameter texts, then `signature` at shifted offsets | Overlays plus `call_signature_details` | `pub` | Probe: after renaming `count`→`total` in memory, `obj.run(count=1)` has signature `(total: int) -> int`, and the open user file shows `missing-argument` / `unknown-argument`. | direct (probe) |

### 1.6 The ten new facts

| Fact | ty API at dee82f0 | Visibility | How it is called / what is missing | Status |
|---|---|---|---|---|
| `PositionFacts.expected_type` | ty records the bidirectional expected type in `ScopeInference.extra.expected_types`, read by `try_expected_type` (types/infer.rs:1171). That method is `pub(crate)`. It is filled only by `store_expected_type` (types/infer/builder.rs:7708), only when the type has string-literal candidates, and only for **open files** (`collects_expected_types`, builder.rs:647). The only public reader is `SemanticModel::expected_string_literal_completions` (semantic_model.rs:675). It covers string literals only, and returns literal values rather than classes. Partial routes: for a call argument, use `call_signature_details(..).argument_to_parameter_mapping` → `parameters[i].ty` → `Type::definition(db, env)` (types.rs:11213) → `TypeDefinition::focus_range` (types/definition.rs). For an annotated assignment, `HasType` on the target. A TypedDict key in a subscript has `typed_dict_key_definition` (ide_support.rs:830). | partly `pub` | Probe: goto-definition on the `"title"` key of `{"title": "t", ...}` passed to a `Movie` (TypedDict) parameter returns nothing. ty does not resolve dict-display keys. The general fact, at any dict display, argument or assignment value, needs a patch: record the `TypeContext` expected type for every expression, not only string completions, regardless of open state, and expose a `pub` reader. | partial → patch |
| `PositionFacts.assignable_to` | `Type::is_assignable_to(self, db, env, target)` (types/relation.rs:540) is `pub` and structural for protocols. Probe: `ty check` rejects `bad: Greeter = Base(1)` and accepts `Hello()`. The input types are the problem: a class's **instance** type is not constructible from outside. `NominalInstanceType` / `ProtocolInstanceType` constructors and `ClassLiteral::to_instance`-style helpers are `pub(crate)` or `pub(super)` (types/instance.rs, class.rs). Only `KnownClass::to_instance` is `pub` (class/known.rs:931). `HasType` on a `StmtClassDef` gives the class-object type, and class objects are not assignable to one another. | `is_assignable_to` is `pub`; the instance types are not | Workaround: a synthetic overlay file `def _p(c: C, p: P): ...`. `HasType` on the two `ast::Parameter` nodes (semantic_model.rs:1121) gives the instance types, then call `is_assignable_to`. This uses one overlay file per request and works with public items only. A clean fix is a one-line patch exposing "instance of class literal", or an IDE helper `class_is_assignable_to(db, class_def, target_def)`. Nominal ABC versus structural Protocol is decided by ty itself. | partial (probe for the relation) |
| `CallBinding` | `call_signature_details` (ide_support.rs:1142), one `CallSignatureDetails` per alternative. `argument_to_parameter_mapping: Vec<MatchedArgument>` is indexed by argument in **source order** (`CallArguments::from_arguments_typed` → `iter_source_order`, types/call/arguments.rs). `MatchedArgument { parameters: [MatchedParameter { index }], matched }` (types/call/bind.rs:8926, :8939) has `pub` fields on an unnameable type, so it is readable. The parameter name comes from `parameters[index].name`. The `form` (positional / keyword / star / starstar) is syntax: `Expr::Starred`, `Keyword.arg == None`. The matched overload: `resolved_call_signature(model, call)` (ide_support.rs:1581) returns the matched entry after full type checking, and `find_active_signature_from_details` (ide_support.rs:1539) gives an arity-based index. | `pub` | Two gaps. (1) `defaulted`, the parameters filled by defaults: `CallSignatureParameter` has no default flag, and `Signature::parameters()` / `Parameter::has_default()` are `pub(crate)` (types/signatures.rs:1396, :6499). The only public trace is the rendered `label` (`label: str = ""`), which a core could parse. Fragile; a one-field patch (`has_default: bool` on `CallSignatureParameter`) fixes it. (2) The overload **index** is not returned. Match `resolved_call_signature`'s result against the `call_signature_details` list by `definition` + `label`. | partial |
| `ReceiverClasses` | `HasType` on the receiver → `Type`, then union elements through `as_union().elements`. Per element: `Type::definition(db, env) -> Option<TypeDefinition>` (types.rs:11213; `TypeDefinition::StaticClass/DynamicClass(Definition)`, types/definition.rs) → `focus_range`. Use `class_object` for `Type::ClassLiteral(_)` / `Type::SubclassOf(_)` / `Type::GenericAlias(_)` against `Type::NominalInstance(_)`. Variants can be matched, payloads ignored. Use `abstract` for `Type::ProtocolInstance(_)`. Alternatively, `ty_ide::HasNavigationTargets::navigation_targets` (ty_ide/src/lib.rs:218) expands unions itself. | `pub` | ABC-ness (`ABCMeta` metaclass, abstract methods) is not public: `is_protocol` / `is_final` / abstract-method helpers are `pub(crate)` (class.rs:907, types/abstract_methods.rs). It can be approximated through the ancestors row by checking whether the MRO holds `abc.ABC` or the class header names `metaclass=ABCMeta`. `Type::definition` returns `None` for intersections, and `SubclassOf` needs checking. **uncertain** | partial |
| `ProbeDiagnostics` | Overlays for the edited files, then `ty_python_semantic::check_file` for each **project file** (`Project::files(db)`, ty_project/src/lib.rs:806), or `ProjectDatabase::check()` (db.rs:245) after `set_check_mode(CheckMode::AllFiles)` (db.rs:288, :392). Salsa re-validates and re-checks only what depends on the edited `File`s. The hover verdict and type text at each span come from `HasType`, the verdict match and `Type::display(db, env)` (types/display.rs:736). | `pub` | There is no public reverse-dependency index, so "dependents" means "all project files, cheap where unchanged". The cost is item 11. Through ty's LSP, only open files report (probe). A linked core removes that restriction. | compose |
| `InferredType` | Rendering: `Type::display(db, env).to_string_parts() -> TypeDisplayDetails { label, targets, details: Vec<TypeDetail::Type(Type)> }` (display.rs:803, :304, :529). Each `TypeDetail::Type` gives `Type::definition` → the class declaration span, for import planning. Variables: `ty_ide::inlay_hints(db, pf, range, &settings)` (ty_ide/src/inlay_hints.rs:363) returns `InlayHint { label.parts[].target(), text_edits }`. Its `text_edits` already contain the annotation insertion plus import edits. Return types: `ty_python_semantic::types::ide_support::inlay_hint_return_type(model, &StmtFunctionDef)` (ide_support.rs:43). Parameters and attributes: `HasType` on `ast::Parameter` / the `self.x` target. Verdict and `Literal`: the verdict match, plus `Type::LiteralValue(_)` among union elements. | `pub` | Gaps. (1) "Fully qualified": `DisplaySettings` qualifies only ambiguous names. Its `qualified` field is private (display.rs:133), so full qualification needs `TypeDetail` targets plus the core's own module paths. (2) **Call-site inference** does not exist in ty. Unannotated parameters are `Unknown`, and unannotated returns are `Unknown` unless `[tool.ty.analysis] return-type-inference = "always"` (ty_project/src/metadata/options.rs:1801; default `"never"`, ty_python_semantic/src/lib.rs:151). The flag is therefore always false, and many verdicts differ from basedpyright's inferred returns. That is a semantic difference, not an API gap. (3) Async functions and generators get no inferred return (options.rs:1789). | partial |
| `ProjectDiagnostics` | `ProjectDatabase::check()` (db.rs:245) or `check_with_reporter` (:258) under `CheckMode::AllFiles`. This is the same code path the `ty check` CLI uses (ty/src/lib.rs:199). Rules and severities come from `Project::rules(db)` (ty_project/src/lib.rs:379), i.e. `[tool.ty.rules]` and `ty.toml`. | `pub` | Same output as the gate checker by construction, if the core and the gate pin the same revision and config. | direct |
| `TypeCompleteness` | Walk declarations and expressions (syntax) and call `HasType::inferred_type` on each. Unknown and Any come from the verdict match. "Partially unknown" (Unknown nested inside, e.g. `list[Unknown]`) is not public: `Type::has_dynamic` is private (types.rs:3222), and `any_over_type` is `pub(super)` (types/visitor.rs:1080). | `pub` except nested detection | An approximation: search the `display()` text for `Unknown`, or walk the `TypeDetail::Type` parts of `to_string_parts()`, which list every component type, and match each against `is_unknown`. The parts walk is probably exact for displayed components, but **uncertain** for elided long unions (`preserve_full_unions`). A clean fix is a patch exposing `has_dynamic`. `ty_python_semantic::pull_types` (lib.rs:75) is the reference walker, but it sits behind the `testing` feature. | partial |
| `IndexMeta.complete` | Not needed as a checker API. In a linked core every answer is a synchronous Salsa query, and there is no background indexing that can answer "early". `complete` is true by construction, unless a write to the database cancels a read (`salsa::Cancelled`), which a single-threaded core avoids. The file count comes from the request. The checker version is fixed at build time (the git rev in `Cargo.lock`). | n/a | The cold-answer problem item 2 measured (7 against 358) is an LSP workspace-indexing artifact. It does not apply to direct queries. | direct (by construction) |
| Incremental update | Overlay text changes → `File::sync_path(&mut db, path)` (ruff_db/src/files.rs:458), or `ProjectDatabase::apply_changes(&[ChangeEvent::Changed{..}])` (ty_project/src/db/changes.rs:97) for on-disk notices. Salsa invalidates dependent queries lazily. `Project::reload` (ty_project/src/lib.rs:461) handles config changes. | `pub` | Cost and invalidation scope are item 11. | direct |

## 2. Gaps that need a checker patch

These fields have no public route, or only a fragile approximation. "Patch" means a change inside
`ty_python_semantic` (git-only fork or upstream PR).

1. **`ancestors` (exact MRO).** `ClassLiteral::iter_mro` is `pub(crate)` (types/class.rs:771). C3 over the public
   direct supertypes (`type_hierarchy_supertypes`) diverges on generic, dynamic, NamedTuple and TypedDict classes and
   on MRO errors. Patch: a `pub fn type_hierarchy_mro(db, env, ty) -> Vec<TypeHierarchyClass>` next to
   `type_hierarchy_supertypes` (types/ide_support.rs:1888). About 15 lines.
2. **`expected_type`.** The bidirectional type context is recorded only for string-literal completions, only in open
   files, and only behind `pub(crate)` (types/infer.rs:1171; builder.rs:647, :7708). Patch: record the expected type
   at dict displays, call arguments and assignment values unconditionally, or under a db flag, and expose
   `SemanticModel::expected_type(expr)`. Touches inference and memory. Medium size.
3. **`assignable_to`.** `Type::is_assignable_to` is public, but a class's instance type cannot be built from outside.
   Today's workaround is a synthetic overlay file. Patch: `pub fn class_instance_type(model, &StmtClassDef) -> Type`,
   or a `class_is_assignable_to(model, class, target)` helper. Small.
4. **`CallBinding.defaulted`.** No default flag on `CallSignatureParameter`, and `Parameter::has_default` is
   `pub(crate)` (types/signatures.rs:6499). Patch: add `has_default: bool` in `CallSignatureDetails::from_binding`.
   Tiny. The matched overload *index* is derivable without a patch.
5. **`ReceiverClasses.abstract` for ABCs.** Protocol shows in the `Type::ProtocolInstance` variant, but ABC-ness is
   `pub(crate)`. Patch, or an approximation through ancestors. Small.
6. **`TypeCompleteness` (partially unknown).** `Type::has_dynamic` is private (types.rs:3222). Patch: make it `pub`.
   Tiny. Without it, the display-parts walk approximates.
7. **`InferredType` call-site inference.** ty does no call-site return inference, and return inference is off by
   default. No patch would make the flag meaningful short of a feature in ty. Record it as a semantic difference
   from basedpyright.

Not gaps but re-implementations: the overlay `System` (ty_server's `LSPSystem` is `pub(crate)` in a git-only crate),
the LSP severity mapping, the vendored-typeshed-to-disk mapping (`ty_ide::cached_vendored_path` is `pub`), the binding
chain (private `resolve_definition_recursive`, composable from `ty_python_core`), and occurrence enumeration with
kinds (syntax).

Parity risks that a patch will not fix, for the conformance corpus to decide:
- `from pkg import base` resolves to the package `__init__`'s implicit submodule binding.
- `goto_definition` maps stubs to sources.
- A class with both `__new__` and `__init__` gives a constructor signature from `__new__` only.
- The verdict mapping of `@Todo` and other dynamic variants is unsettled.
- Unannotated returns are `Unknown` by default.
- ty adds an `undefined-reveal` warning in literal probes.

## 3. Hosting and overlays

Crates and publishing:
- **On crates.io**, at 0.0.23, published 2026-11-19 as part of Ruff 0.17.6: `ty_python_semantic`, `ty_python_core`,
  `ty_module_resolver`, `ruff_db`, `ty_vendored`, `ty_site_packages`, `ty_combine`, and the `ruff_python_*` /
  `ruff_source_file` / `ruff_text_size` crates.
- **Git-only** (`publish = false`): `ty_ide`, `ty_project` and `ty_server`.
- The pinned revision dee82f0 (2026-12-05) is **newer** than crates.io 0.0.23, although its `Cargo.toml` still says
  0.0.23. The crates.io artifacts are therefore not this revision, and the git-only crates depend on their siblings by
  path. A linked core must take the whole stack from the git rev. `checker-spike/rust/ty/Cargo.toml` already does.
- `salsa` 0.28.7 comes from crates.io. MSRV is Rust 1.98.
- `ty_python_semantic`'s README states: "This crate is an internal component of Ruff. The Rust API exposed here is
  unstable and will have frequent breaking changes." No `#[unstable]` gating or `doc(hidden)` is used. Instability
  shows as `pub(crate)` re-exports (`ClassLiteral`, `Signature`, `CallableType`, `TypedDictType`) and as churn: this
  revision introduced `ProgramFile` and `Program` per file, and every ty_ide entry point now takes
  `ProgramFile<'_>`.

Database:
- `ty_project::ProjectDatabase` (ty_project/src/db.rs:100) implements `ty_project::Db`, `ty_python_semantic::Db` and
  `ruff_db::Db`, which every ty_ide function takes.
- Build it with `ProjectDatabase::fallible(metadata, system)` (db.rs:129) or `use_defaults` (:137).
- Use `set_check_mode(CheckMode::AllFiles)` for project-wide diagnostics. In `OpenFiles` mode, `check_file` hides
  non-open files.
- Open files matter for one more reason: open state switches on expected-type collection.
- It is `Clone`, for snapshots. Writes (`system_mut`, `apply_changes`, `sync_path`) cancel outstanding readers.

Overlays:
- ty_server keeps open documents in an `Index` and wraps the OS `System` in `LSPSystem`
  (ty_server/src/system.rs:72). It serves `read_to_string` and `path_metadata` (revision = document version) from
  the index and delegates everything else, including `read_directory`. On open it applies
  `ChangeEvent::Opened(path)` and `project.open_file(db, file)` when the file is included (session.rs:1405–1437).
  All of this is `pub(crate)`.
- A linked core writes its own `System` impl (the trait is `pub`, ruff_db/src/system.rs:52) holding a
  path→(text, revision) map. It is reached through `db.system_mut().as_any_mut().downcast_mut()`.
- After each `open` or `change`, call `File::sync_path`. For a path **not on disk**, the overlay must also appear in
  `read_directory` results, and the parent directory must be re-synced, or module resolution will not see it. The
  probe shows that ty's own LSP has this hole.
- `ruff_db::system::MemoryFileSystem` / `InMemorySystem` (system/test.rs:372) exist but replace the OS view rather than
  overlay it.

Config discovery:
- Use `ty_project::ProjectMetadata::discover(&root, &system)` (ty_project/src/metadata.rs:181), then
  `apply_configuration_files(&system)` (:517) for the user-level `ty.toml`.
- This finds `pyproject.toml [tool.ty]` or `ty.toml` walking up from the root, exactly as `ty check` does
  (ty/src/lib.rs:176–199).
- The Python environment comes from `ProjectMetadata::python_environment` / the `environment` options and uv
  discovery (`ty_project::uv`). Item 5 covers this in depth.

## 4. Probes run

All probes were against ty 1.2.0 (`ty server` through a scratch copy of `checker-spike/fixtures/lsp/lspclient.py`,
with paths repointed to the scratchpad) and `ty check`. The fixture is
`<scratchpad>/item2probe/proj`.
It has the modules `pkg/{__init__,base,mid,use}.py`. The scripts are `probe1.py` and `probe2.py` in that
`item2probe/` folder.

| Probe | Result | Cells it settles |
|---|---|---|
| definition at `Base(3, ...)` callee, keyword `label=`, `obj.run`, `count=`, `x.run` (unannotated), `y.run` (`Any`) | class only (`base.py:4:7`), parameter, method, parameter, `[]`, `[]` | declarations, definition |
| definition through `from pkg.mid import Kid` where mid does `from pkg.base import Child as Kid` | final class `base.py:14:7` (aliases resolved; no chain returned) | declarations, bindings (chain must be composed) |
| definition at `base` in `from pkg import base as b` | `pkg/__init__.py:1:6` (submodule binding in package `__init__`), not `pkg/base.py` | declarations parity risk |
| definition at a `"Base"` forward reference, at `pkg.base.Base` | `base.py:4:7` both | forward-reference, module/member |
| definition at `__all__` entry `"Base"` | `[]` | all-entry needs its own lookup |
| definition at TypedDict key `"title"` in a dict display passed to `take_movie(m: Movie)` | `[]` | expected_type missing |
| typeDefinition at `obj`, `kid`, at `name: str` | `Base`, `Child`, `~/.cache/ty/vendored/typeshed/<hash>/stdlib/builtins.pyi` | type_definition; vendored paths |
| hover at unannotated param, `Any` param, result of `NoReturn` call, untyped call result, member of unknown receiver | `Unknown`, `Any`, `Never`, `Unknown`, `Unknown` | verdict, access, receiver |
| signatureHelp at `Base(..)`, `WithNew(1, b=2)`, overloaded `over(..)`, union-typed `fn(count=3)` | 1 (`__init__`); 1 (`__new__` only: `(a: int)`); 2 overloads; 3 alternatives (method + 2 overloads) | signature, CallBinding |
| prepareTypeHierarchy + supertypes on `class Child(Base, dict[str, int])` | `Base` (base.py:4), `dict` (builtins.pyi:3101): direct bases only | ancestors partial |
| `ty check`: `reveal_type(Child.__mro__)` | `tuple[type, ...]`, so the MRO cannot be recovered by a text probe | ancestors |
| `ty check`: `bad: Greeter = Base(1)`, `ok: Greeter = Hello()` | error only on `bad` (structural protocol assignability works internally) | assignable_to |
| in-memory: `Literal["fast","slow"]` → sentinel, `if reveal_type(m) == "fast"` | `revealed-type` sev 3 at the operand (line 21 col 19 = `reveal_type(` + 12), message holds the sentinel; plus `undefined-reveal` sev 2; revert restores the prior set | literal probe |
| in-memory: rename `count`→`total` in base.py, signatureHelp at `obj.run(count=1)` in use.py | `(total: int) -> int`; use.py now `missing-argument` / `unknown-argument`; non-open `mid.py` pull → `[]` | keyword-signature probe; diagnostics only for open files over LSP |
| in-memory: `getattr(obj, "run")` → `(obj).run`, definition at `run` | `base.py:10:9` | string-member probe |
| didOpen `pkg/ghost.py` (not on disk); definition and diagnostics in it; then `pkg/other.py` imports it | ghost answers (definition, `invalid-assignment`); other gets `import-not-found` and `Revealed type: Unknown` | overlays: non-disk files invisible to import resolution (source: `directory_listing` + `LSPSystem::read_directory` delegation) |
| `workspace/diagnostic` | timed out after 60 s (not pursued) | none |

Not probed, settled from source only: the bindings chain composition, the members lookup through the semantic index,
`call_signature_details` argument mapping (source order), `inlay_hint_return_type`, `TypeCompleteness`, and the
overlay-`System` approach for files not on disk. The last one is marked uncertain above.
