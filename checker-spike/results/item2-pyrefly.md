# DEV-2584 item 2: trmv's checker contract mapped onto Pyrefly 1.5.2's Rust APIs

Pinned source: Pyrefly tag 1.5.2, commit `0fab2def9d98eb5dd94cb9ae4efef59d3857024a`. All paths below are relative to
`~/.cargo/git/checkouts/pyrefly-95caa5e33622d5af/0fab2de/`.

**Visibility.** `pyrefly/lib/lib.rs` declares `state`, `alt`, `binding`, `lsp`, `module` and `query` as `pub`. Most of
them are also `#[doc(hidden)]`, so they are reachable but carry no stability promise. `export`, `error`, `solver` and
`report` are private `mod`s. A `pub` item inside a private module can be used only when the compiler infers its type
(you can call its methods and read its fields). You cannot name it, so you cannot match on its enum variants. "pub"
below means reachable from outside the `pyrefly` crate. `pyrefly_python`, `pyrefly_types`, `pyrefly_build` and
`pyrefly_config` are workspace crates with `pub mod`s. The ruff crates are the crates.io `ruff_python_ast` and
`ruff_python_parser` 0.0.21 (`pyrefly/Cargo.toml:87-88`), so a core can depend on the same versions.

**Calling convention.** Every query is a method on `pyrefly::state::state::Transaction<'a>` (`state/state.rs:969`),
which borrows a `State` (`state/state.rs:4074`). Each method takes a `pyrefly_build::handle::Handle`
(`crates/pyrefly_build/src/handle.rs:43`). Positions are UTF-8 `TextSize`, not LSP positions. Convert with
`pyrefly_python::module::Module::to_lsp_position` / `from_lsp_position` (`crates/pyrefly_python/src/module.rs:134/147`),
getting the `Module` from `Transaction::get_module_info` (`state/state.rs:1360`).

What a query can read depends on how far the queried file was run:

- **AST, answers and expression traces** need `Require::Everything` (`state/require.rs`: `keep_ast`,
  `keep_answers_trace`). This covers `get_ast`, `get_answers`, `get_type_trace`, `get_all_overload_trace` and
  `find_definition` on that file.
- **Dependency modules** are loaded at `Require::Exports` unless run higher.

The `get_type_trace`, `get_expected_type_trace` and `get_all_overload_trace` methods cited in the table belong to
`Answers`, obtained via `Transaction::get_answers`.

Legend: **available** = pub API answers it directly; **composite** = pub APIs plus a syntactic walk; **missing** = no
pub path, needs a patch (or a reimplementation outside Pyrefly, said so). "(probe)" = the cell rests on a probe below.

## 1. `Occurrence`

| Field | Pyrefly API (pinned) | How it is called | Visibility | Status / notes |
|---|---|---|---|---|
| `span` (every occurrence of a name in a file) | No enumerate-by-name API. `Transaction::get_ast` (`state/state.rs:1196`) returns the ruff `ModModule`. Walk it for `ExprName`, `ExprAttribute.attr`, `Keyword.arg`, `Alias.name/asname`, `StmtImportFrom.module`. For string annotations, use `pyrefly_python::ast::Ast::parse_type_literal` (`crates/pyrefly_python/src/ast.rs:203`), with the exact-source rule of `exact_forward_ref` (`state/lsp.rs:388`, private). | Needs the file at `Require::Everything`, otherwise parse `Module::contents()` with `Ast::parse` (`ast.rs:155`). ruff stores a dotted module name (`import a.b.c`) as one `Identifier`, so split it per component, as `find_definition` does (`state/lsp.rs:3239-3252`). | pub | **composite.** The reference APIs are not a substitute: `find_local_references` (`state/lsp.rs:4707`) and `find_global_references_from_definition` (`state/lsp.rs:6196`, `&mut self`) miss keyword references to dataclass fields and to `__init__` parameters (probe). |
| `kind` | Pyrefly has the classifier: `IdentifierContext` (`state/lsp.rs:508`), `identifier_from_covering_nodes` (`state/lsp.rs:1121`), `identifier_at` (`state/lsp.rs:1076`). All three are `pub(crate)`. | Reimplement over `Ast::locate_node` (`ast.rs:504`, pub), which returns the covering node chain. **member**: `ExprAttribute.attr`. **keyword**: `Keyword.arg` in `Arguments` of `ExprCall`. **import/alias**: `Alias` under `StmtImportFrom` (name vs asname), or `StmtImport` asname. **module**: `StmtImport` alias name or `StmtImportFrom.module`. **forward-reference**: a name parsed from a string. ruff parses f-string fields as real expressions, so those are **name**. **all-entry**: Pyrefly's computed `__all__` entries (`Exports::dunder_all_name_at`, `pub(crate)`, in the private `export` mod) are unreachable. Walk `__all__ = [...]`, `+=`, `.append`, `.extend` as pyright's `getDunderAllInfo` does. | classifier `pub(crate)`; ruff and `Ast` pub | **composite** (syntax only). |
| `declarations` | `Transaction::find_definition(&Handle, TextSize, FindPreference) -> Result<Vec1<FindDefinitionItemWithDocstring>, EmptyResponseReason>` (`state/lsp.rs:3089`). It gives `module` + `definition_range` (the name span). Map to a path with `pyrefly::lsp::module_helpers::to_real_path` (`lsp/module_helpers.rs:30`, which materialises bundled typeshed). | Build the preference as `let mut p = FindPreference::default(); p.resolve_call_dunders = false; p.prefer_pyi = false; p.include_interpreter_stdlib = true;`. Struct-update syntax fails outside the crate because `replacement_policy` is `pub(crate)` (`state/lsp.rs:300`). Avoid `goto_definition` (`state/lsp.rs:3567`): it resolves `Plain(...)` to `__init__`, not to the class (probe). | pub (`FindPreference.replacement_policy` `pub(crate)`) | **available** for names, members, imports, aliases, forward references and `__all__` entries (`state/lsp.rs:3118`) (probe). **Keywords: wrong (probe).** `find_definition_for_keyword_argument` (`state/lsp.rs:2967`, private) reads the AST only: the callee's own class body, then that class's `__init__` (`state/lsp.rs:1337`), or the callee def's `args`/`kwonlyargs` (`state/lsp.rs:1310`). Results: an inherited dataclass field gives the subclass name. An inherited `__init__` parameter gives the subclass name. A `**kw` keyword gives the function's name. A keyword of overload 2 gives overload 1's name. A `__call__` keyword gives nothing or the variable. Two fixes, see Gaps 3: rebuild the resolution from pub parts, or patch `refine_*`. |
| `bindings` (import bindings passed through, in order) | `pyrefly::state::ide::key_to_intermediate_definition(&Bindings, &Key) -> Option<IntermediateDefinition>` (`state/ide.rs:69`). Get the `Bindings` from `Answers::bindings()` (`alt/answers.rs:1390`). `IntermediateDefinition::NamedImport(import_range, module, name, original_name_range)` (`state/ide.rs:45`) is hop 1, with this file's binding span. | Hop 1: call it with `Key::BoundName(ShortIdentifier::expr_name(..))`. Next hop: `Transaction::import_handle(handle, module, None)` (`state/state.rs:1539`). In that module, find the module-scope `from … import name [as name]` (AST walk), build `Key::Definition(ShortIdentifier::new(id))` and call again. Stop at `Local` or `Module`. Pyrefly's own hop resolver `resolve_named_import` (`state/lsp.rs:1772`, `pub(crate)`) skips over re-exports via `ExportLocation::OtherModule` (`export/exports.rs:114`, private mod), which carries no span. `goto_declaration` (`state/lsp.rs:3630`) returns hop 1 only (probe: `c.py:2:28`). | pub | **composite.** Intermediate modules need answers (`Require::Everything`), or a self-parse plus an AST rule. Conditional imports: Pyrefly follows `Phi` `branches[0]` (`state/ide.rs`), pyright follows all declarations. trmv's `.cjs` follows only `from M import X [as Y]` (ImportFromAs), not `import a as b`. |
| `receiver` (member access verdict) | `Answers::get_type_trace(TextRange)` (`alt/answers.rs:1834`) on the receiver's range `attr.value.range()`. For a name or attribute receiver, as the `.cjs` does: `Transaction::get_type_at_preserving_declaration` (`state/lsp.rs:1606`). | Verdict from `pyrefly_types::types::Type`, walking `Type::Union` members. `Any(Implicit \| Error \| MissingImport)` → Unknown; `Any(Explicit)` → Any; `Never(NoReturn \| Never)` → Never (`crates/pyrefly_types/src/types.rs:637/645`). The display maps the first three to "Unknown" (`display.rs:1737`); probe hover: `p: Unknown`, `q: Any`. The `.cjs` rule "suppressed when the member's declaration is itself untyped" composes from `find_definition` + verdict. | pub | **available.** Pyrefly's notion of an untyped value is `AnyStyle::Implicit` (plus `Error` and `MissingImport` recovery). `Type::contains_implicit_any` (`types.rs:1561`) covers partially unknown types. |

## 2. `PositionFacts`

| Field | Pyrefly API (pinned) | How it is called | Visibility | Status / notes |
|---|---|---|---|---|
| `definition` | `Transaction::find_definition` (`state/lsp.rs:3089`), as for `declarations` | same preference | pub | **available**, same keyword caveat. |
| `type_definition` | `Transaction::goto_type_definition` (`state/lsp.rs:3731`) returns `Vec<TextRangeWithModule>`. Internally `get_type_at` + `pyrefly::lsp::module_helpers::collect_symbol_def_paths` (`lsp/module_helpers.rs:81`); a function-valued type goes to its `def`. | `&self`, handle, `TextSize` | pub | **available** (probe: `u` → class `Model`). |
| `verdict` (hover type) | `Transaction::get_type_at_preserving_declaration` (`state/lsp.rs:1606`), then classify as for `receiver` | Not `get_type_at` (`state/lsp.rs:1592`): in callee position it substitutes the chosen overload or constructor signature (probe: hover on `M(` shows `def Model(self, field, name)`). | pub | **available.** |
| `access` (receiver verdict of a member name) | as `Occurrence.receiver` | `ExprAttribute` found via `Ast::locate_node` | pub | **available.** |
| `ancestors` (MRO, each by its name span, including e.g. builtins.pyi) | Class from `get_type_at` on the class name (`Type::ClassDef(cls)`). MRO from `Transaction::get_solutions(class_handle)` (`state/state.rs:1152`), then `Solutions::get_hashed_opt(Hashed::new(&KeyClassMro(cls.index())))` (`alt/answers.rs:998`; `KeyClassMro` is `Exported`, `binding/binding.rs:777`). Iterate `ClassMro::ancestors(stdlib)`, which ends in `object`, or `ancestors_no_object()` (`alt/types/class_metadata.rs:893/886`). For each class: `ClassType::class_object()`, then `Class::range(&env)` / `Class::module(&env)` (`crates/pyrefly_types/src/class.rs:539/544`), with `env = Transaction::type_env(h)` (`state/state.rs:1185`). | The defining module needs `Solutions`. Run it at `Require::Errors` or above first. **Uncertain** whether a dependency that only reached `Require::Exports` has `Solutions`. The solver-side `get_mro_for_class` (`alt/class/classdef.rs:120`) needs an `AnswersSolver`, which only `pub(crate)` `ad_hoc_solve` makes. | pub | **available.** Bundled typeshed spans come from Pyrefly's own typeshed, materialised under `/tmp/pyrefly_bundled_typeshed_<hash>/` (probe hover link). Spans in `builtins.pyi` therefore differ from basedpyright's typeshed copy, so goldens holding them would differ. |
| `members` (requested names a class outside the project declares) | `Transaction::get_class_fields(&Handle, &Class) -> Option<ClassFields>` (`state/state.rs:1170`), then `ClassFields::contains(&Name)` (`class.rs:254`) | "Outside the project": `ModulePath::details()` (bundled typeshed or site-packages) vs `ConfigFile::project_includes` from `Transaction::get_config` (`state/state.rs:1208`). Pyrefly's own `is_third_party_module` (`state/lsp.rs:4535`) is private. | pub | **available.** |
| `signature` (per alternative: overloads, union members, constructor, `__call__`; the names each binds by keyword) | Find the call: walk ruff for an `ExprCall` whose func, or one of whose keywords, is at the position (`callee_at`, `state/lsp.rs:1290`, private). Alternatives: (a) `Answers::get_all_overload_trace(call.arguments.range) -> Option<(Vec<Callable>, Option<usize>)>` (`alt/answers.rs:1863`). It is recorded for overloaded calls (`alt/overload.rs:527`), for constructor calls (metaclass `__call__`, `__new__`, `__init__` at `alt/call.rs:1444/1537/1619`) and for `call_method*` (`alt/call.rs:1086/1119`). (b) Otherwise `get_type_trace(callee_range)`, then `Function` / `Overload` / `BoundMethod` / `Union` / `Callable`. Names: `Callable.params` as `Params::List` of `Param::{PosOnly, Pos, VarArg, KwOnly, Kwargs}` (`crates/pyrefly_types/src/callable.rs:449`); keyword-bindable = `Pos` \| `KwOnly`. Drop `self` as `normalize_singleton_function_type_into_params` does (`lsp/wasm/signature_help.rs:407`, `pub(crate)`). | Signature help's `get_callables_from_call` (`lsp/wasm/signature_help.rs:196`) is `pub(crate)`. | pub (pieces) | **partial.** Missing without a patch: a union member that is a class, or an instance with `__call__`, whose call has no recorded trace. Those need `constructor_to_callable_for_class_def` (`alt/call.rs:3006`) or `TypeOrder::instance_as_dunder_call` (`solver/type_order.rs:148`). Both sit behind `Transaction::ad_hoc_solve` (`state/state.rs:2678`, `pub(crate)`) or `coerce_type_to_callable` (`state/lsp.rs:1706`, `pub(crate)`). **Uncertain** whether a class with both a custom `__new__` and `__init__` keeps both traces at one range (pyright merges them). |
| `callee` verdict | `get_type_trace(callee_range)` + classify | as above | pub | **available.** |

## 3. `followed` facts

| Field | Pyrefly API | How it is called | Visibility | Status |
|---|---|---|---|---|
| definitions of classes/functions the export's definitions reach | `find_definition` at each base, class-body annotation, decorator and parameter annotation name (the `.cjs` `follow*` rules) | AST of the definition's module: `get_ast` at `Require::Everything`, or self-parse with `Ast::parse`. `get_ast_or_parse_module` (`state/lsp.rs:3043`) is `pub(crate)`. Skip third-party and typeshed by `ModulePath::details()` + config. `find_definition` needs the followed module itself at `Require::Everything`, so following costs a full check of each reached module. | pub | **composite**, no patch. |

## 4. Requests besides the export

| Request | Pyrefly API | How it is called | Visibility | Status / notes |
|---|---|---|---|---|
| `definition` at a position | `find_definition` with the preference above, then `to_real_path` | handle per path (see Hosting) | pub | **available.** |
| `diagnostics` of one file as its current text stands | `Transaction::get_errors([&h])` (`state/state.rs:1217`), then `Errors::collect_errors()` (`state/errors.rs:401`), taking `.shown`. Or `collect_lsp_error_refs_with_baselines` (`state/errors.rs:554`), which the LSP's `document_diagnostics` (`lsp/non_wasm/server.rs:6571`) uses. `Error` lives in the private `error` mod; its methods (range, kind, severity, message) work through inference. | after `run(&[h], Require::Errors or above)` | pub (type unnameable) | **available.** Probe: pull diagnostics answer even though `diagnosticProvider` is `null`. Errors show only when the project config covers the file. `reveal_type` without `from typing import reveal_type` adds an **error** `unimported-directive` (probe); basedpyright adds none. The reveal itself is severity 3, code `reveal-type`, message `revealed type: Literal['__la_probe_sentinel__']`. |

## 5. In-memory texts and the probes

| Need | Pyrefly API | How it is called | Visibility | Status / notes |
|---|---|---|---|---|
| open a file with text not on disk (including a file that does not exist) | `Transaction::set_memory(Vec<(PathBuf, Option<Arc<FileContents>>)>)` (`state/state.rs:2939`). Handle: `pyrefly::lsp::non_wasm::module_helpers::make_open_handle(&State, &Path)` (`lsp/non_wasm/module_helpers.rs:69`), which is `ModulePath::memory(path)`. Then `Transaction::run(&[h], Require::Everything, None)` (`state/state.rs:2664`). | `FileContents::from_source(text)` (`state/load.rs`) | pub | **available** (probe: a file absent from disk is checked, imports resolve, and `bad-assignment` is reported). |
| change it and ask again | `set_memory` again, then `run`. Text identical to the current overlay is a no-op (`state/state.rs:2943`). | — | pub | **available for the edited file itself.** |
| …and its **importers** see the change | none | A memory handle is a separate `ModulePath`. Importers resolve the module to `ModulePath::filesystem` and read it from disk (`Load::load_from_path`, `state/load.rs:94`). `set_memory` invalidates only memory paths (`state/state.rs:2944`). The LSP itself says memory handles "exist only for open-file diagnostics" (`server.rs:4002`). | — | **missing** (probe: `a.py` edited in memory with field `name`→`nom`; the open `c.py` still resolves `u.name` as `str` and reports nothing). Patch in Gaps 1. |
| probe isolation | an uncommitted `State::transaction()` / `new_transaction` (`state/state.rs:4272/4199`): `set_memory` + `run` on it, then drop it. Committed state is untouched. | — | pub | **available.** |
| Literal probe (`literal_rename.py`: substitute in candidate files, pull diagnostics of `pulled` files, reveal sentinel) | `set_memory` + `run` + `get_errors` | — | pub | **partial.** Correct only when every pulled file is itself an edited file. Dependents are stale (Gaps 1). The probe text must import `reveal_type` or ignore `unimported-directive`, otherwise its before/after error sets differ. |
| string-member probe (`member_scan.probe_round`: the queried file is opened as its probe text; `definition` + `access` at each probe access) | `set_memory` + `find_definition` + receiver trace on the memory handle | — | pub | **available**: the queried file is the edited one. |
| keyword-signature probe (`keyword_links.signature_round`: the file declaring the parameter is renamed in memory; `signature` asked at call sites in other files) | none | The call sites are importers of the edited file. | — | **missing**: stale without the Gaps 1 patch. |

## 6. New checker facts (from `dev2587-item6.md`)

| Fact | Pyrefly API | How it is called | Visibility | Status / notes |
|---|---|---|---|---|
| `PositionFacts.expected_type` | `Transaction::get_expected_type_at(&Handle, TextSize) -> Option<Type>` (`state/lsp.rs:1678`): the active call-argument parameter type, or the solver-recorded `Answers::get_expected_type_trace(range)` (`alt/answers.rs:1839`) at annotated assignments, returns, attribute/subscript targets, TypedDict values and yields. Spans via `collect_symbol_def_paths`. | A dict-display key's field: the expected type of the dict, then `get_class_fields(..).field_decl_range(key)` (`class.rs:343`) over the MRO. `find_definition` resolves only `d["k"]` subscripts (`typed_dict_key_at`, `state/lsp.rs:2797`). | pub | **composite.** **Uncertain** for a dict display passed where a dataclass or pydantic model is expected (no TypedDict context). |
| `PositionFacts.assignable_to` | Nominal (ABC): from the MRO above. Structural (Protocol): `AnswersSolver::is_subset_eq` (`alt/solve.rs:721`), only via `ad_hoc_solve` (`pub(crate)`). Without a patch: `pyrefly::query::Query::is_subtype(module, path, lt, gt)` (`query.rs:1713`, also re-exported under `pyrefly::library::library::library::library::Query`). It checks type-expression strings in a snippet module on its own `State`. | `Query` keeps a second `State`. | ABC pub; Protocol `pub(crate)` | **partial**: the ABC case is available; the Protocol case needs the `ad_hoc_solve` patch or a second `Query` state. **Uncertain**: cost, and whether `Query` resolves project classes by qualified name in every layout. |
| `CallBinding` | Alternatives and the matched overload: `get_all_overload_trace` (`alt/answers.rs:1863`), which returns the chosen index. Argument→parameter matching: not recorded anywhere (it happens inside `alt/callable.rs` and leaves no trace). | `defaulted` = optional parameters left unbound | partial | **missing** for the argument→parameter map: reimplement Python's binding over `Params` (deterministic, outside Pyrefly) or patch a trace record. Alternatives without a trace: as `signature`. |
| `ReceiverClasses` | `get_type_trace(receiver range)`, union-expanded. `Type::ClassType(ct)` → `ct.class_object()` (instance). `Type::ClassDef(c)` or `Type::Type(ClassType)` → `class_object = true`. Abstract: `Class::is_protocol(&env)` (`class.rs:548`). For an ABC, read class metadata from `Solutions` (`KeyClassMetadata` / `KeyAbstractClassCheck` are `Exported`, `binding/binding.rs:733/821`). Spans via `Class::range` / `Class::module`. | Unknown/Any/Never components as `receiver` | pub | **available.** **Uncertain**: unwrapping `SelfType` / `Quantified` bounds needs no solver for plain bounds, but there is no pub helper. |
| `ProbeDiagnostics` (diagnostics of every dependent of edited in-memory files, plus hover verdict and type text at spans) | `set_memory`; `Transaction::get_transitive_rdeps(h)` (`state/state.rs:1431`); `run(rdeps, Require::Errors)`; `get_errors`. Type text via `Type` display (`pyrefly_types` `display.rs`, `TypeDisplayContext`). | — | pub | **missing** until Gaps 1. The verdict and type-text parts are available. |
| `InferredType` | `Transaction::inferred_types(h, return_types, containers)` (`lsp/wasm/inlay_hints.rs:767`) covers unannotated returns and empty containers, and **drops** `Any` results (`!x.is_any()`). `Transaction::infer_parameter_annotations(h, &mut CancellableTransaction)` (`inlay_hints.rs:669`) does call-site inference for unannotated parameters via global references. Otherwise `get_type_at` on the declaration name; class spans via `collect_symbol_def_paths`; verdict via `contains_implicit_any`; `Type::Literal` for "holds a Literal". | The import-ready, fully qualified printer of `pyrefly infer` (`hint_to_string`, `importable_name_for_qname` in `commands/infer.rs`) is private. | pub (printer private) | **composite.** Copying the printer (≈40 lines) or making it pub is a trivial patch. |
| `ProjectDiagnostics` | `IncrementalChecker::new(..)` then `.check(&CategorizedEvents)` returns `IncrementalCheckResult.diagnostics: Vec<Error>` (`commands/check.rs:1516/1580`, re-exported in `pyrefly::library::…`). Or an own transaction over `ConfigFinder::checkpoint(files)` handles + `get_errors`. | under the project's Pyrefly config | pub | **available.** Rules and severities are Pyrefly's, not basedpyright's: identical to the gate only if Pyrefly is the gate checker. |
| `TypeCompleteness` | CLI `pyrefly coverage report` (`commands/coverage.rs`): JSON per symbol, typed/any/untyped slot counts with line and column, for declarations only (function parameters and returns, attributes, variables, properties). No per-parameter location, no expressions. The library side (`commands/coverage/collect.rs:1966 collect_module_reports`) sits in a private `mod collect`. Per expression: AST walk + `get_type_trace(expr.range())` + `is_any` / `contains_implicit_any`. | — | CLI only; walk pub | **composite.** The per-declaration API needs a one-word `pub mod collect` patch or the CLI. |
| `IndexMeta.complete` | `Transaction::run` is synchronous: when it returns, every requested handle has reached the require level. `CancellableTransaction::run` (`state/state.rs:4038`) returns `Err(Cancelled)` if cancelled. File count = handles; checker version `pyrefly::VERSION` (`lib.rs:64`). | — | pub | **available by construction**: there is no partial "cold" answer. |
| incremental update | `State::new_committable_transaction` (`state/state.rs:4282`). Inside it: `set_memory`, `invalidate_disk(&[PathBuf])` (`state/state.rs:2960`), `invalidate_events(&CategorizedEvents)` (`state/state.rs:2749`), `invalidate_config` (`state/state.rs:2841`). Then `run`, then `State::commit_transaction` (`state/state.rs:4311`). Fine-grained invalidation: `ModuleChanges` / `ModuleDeps::invalidated_by` (`state/state.rs:361/616`). | — | pub | **available** for disk changes. In-memory changes reach importers only after Gaps 1. Cost is item 11. |

## Gaps that need a checker patch

1. **Importers do not see in-memory text.** This blocks `ProbeDiagnostics`, the keyword-signature probe, and the Literal
   probe whenever a pulled file is not itself edited. Confirmed by probe. Patch, about 10 lines:
   - `Load::load_from_path` (`state/load.rs:94`): in the `FileSystem(path)` arm, consult `memory_lookup.get(path)` before
     reading the disk.
   - `Transaction::set_memory` (`state/state.rs:2939-2957`): also invalidate `ModulePath::filesystem(path)`.

   Alternatives with no patch are worse: write a scratch copy of the project, or open the whole project as memory
   handles (importers would still resolve to filesystem paths).
2. **No solver access from outside.** `Transaction::ad_hoc_solve` (`state/state.rs:2678`) and `TransactionHandle`
   (`state/state.rs:3243`) are `pub(crate)`. This blocks:
   - the Protocol case of `assignable_to` (`is_subset_eq`);
   - constructor and `__call__` signatures when no call trace exists (`constructor_to_callable_for_class_def`,
     `instance_as_dunder_call`);
   - `coerce_type_to_callable`.

   Patch: two visibility changes. Partial workaround: `Query::is_subtype` on a second state.
3. **Keyword-argument declarations are AST-only.** `find_definition`'s keyword path (`state/lsp.rs:1310/1337/2984`)
   gives a wrong declaration for:
   - inherited dataclass fields;
   - inherited `__init__` parameters;
   - `**kwargs` targets;
   - non-first overloads;
   - `__call__`.

   Confirmed by probe. Either patch `refine_*` to walk the callee's callables and MRO, or rebuild the resolution outside
   from pub parts:
   - call traces, then `FuncMetadata.kind.as_func_def_id()` (`crates/pyrefly_types/src/function.rs:548`);
   - `Bindings::function_def_range` (`binding/bindings.rs:755`);
   - the parameter found in that def's AST;
   - for synthesized `__init__`, `ClassFields::field_decl_range` over the MRO.

   The same AST-only rule makes `find_local_references` miss `Model(f=...)` and `Plain(tag=...)` keywords
   (`state/lsp.rs:5116/5142`; probe: references of `Base.field` and of `Plain.__init__`'s `tag` are `[]`). trmv's
   enumerate-then-resolve design does not use references, so only the declaration side matters.
4. **`CallBinding`'s argument→parameter map is never recorded.** Patch a trace in `alt/callable.rs`, or reimplement the
   binding rules over `Params` (no checker semantics beyond the alternatives are needed).
5. **Visibility papercuts.** None blocks anything; each has a workaround:
   - private `mod export` (`ExportLocation` cannot be matched);
   - private `commands::coverage::collect`;
   - private `infer` printer;
   - `pub(crate)`: `IdentifierContext` / `identifier_at`, `get_callables_from_call`, `get_ast_or_parse_module`,
     `FindPreference.replacement_policy` (so `ImportReplacementPolicy::Bypass`, which `goto_definition` uses, cannot be
     set).

   One-word patches each.

## Hosting and overlays

**Hosting.**

- A linked core owns one `State` (`State::new(ConfigFinder, ThreadCount)`, `state/state.rs:4109`).
- Each change (`open`/`change`) is a `new_committable_transaction(Require::Exports, None)` + `set_memory` + `run(open
  handles, Require::Everything)` + `commit_transaction`. This is what the LSP's `validate_in_memory_for_transaction`
  does (`lsp/non_wasm/server.rs` ≈3270).
- Each query (`definition`, `export`, `diagnostics`) runs on `state.transaction()` (`Require::Exports` default; the
  queried files must already be at `Require::Everything`, or be run on that transaction first).
- A probe is an uncommitted transaction: `set_memory` + `run` + query, then drop.
- `Transaction<'a>` borrows the `State`, so the core keeps the `State` in its struct and creates transactions per
  request.

**Handles.**

- Open files: `make_open_handle` (`ModulePath::memory`).
- Disk files: `config_finder.python_file(ModuleNameWithKind::guaranteed(ModuleName::unknown()), &ModulePath::filesystem(p)).handle_from_module_path(..)`
  (`crates/pyrefly_config/src/config.rs:1596`), mirroring `handle_from_module_path` (`lsp/non_wasm/module_helpers.rs:53`,
  `pub(crate)`).
- The LSP uses the memory handle for open files and the filesystem handle otherwise (`server.rs:7435`). A file opened
  by trmv therefore has two module identities, and importers use the disk one (Gaps 1).
- The sidecar's UTF-16 positions convert through `Module::to_lsp_position` / `from_lsp_position`.

**Config.**

- `pyrefly::library::library::library::library::default_config_finder(None)` (`commands/config_finder.rs:301`) searches
  upward for:
  1. `pyrefly.toml`, or `pyproject.toml` with `[tool.pyrefly]`;
  2. then a `pyproject.toml` holding `[tool.pyright]` / `[tool.mypy]` / `[tool.ruff]` as root markers;
  3. then `pyrightconfig.json` / `mypy.ini` (`crates/pyrefly_config/src/finder.rs:205-243`).
- With no Pyrefly config, `apply_unconfigured_resolver_if_applicable` (`commands/config_finder.rs:120`) runs
  `resolve_unconfigured_config` (`crates/pyrefly_config/src/resolve_unconfigured.rs` ≈83). It migrates a nearby
  pyright/basedpyright/mypy config in memory (`migration/pyright.rs:640-666`, handling `[tool.basedpyright]` and its
  `recommended` default), otherwise it uses preset `basic`.
- That explains the known 0-of-5 with no config versus 5 with `--preset default`.
- `default_config_finder_with_overrides(ConfigOverrideArgs, ..)` (`commands/config_finder.rs:337`) lets the core force a
  preset.
- A probe confirmed `[tool.pyrefly] preset = "default"` in `pyproject.toml` is honoured by both `pyrefly check` and the
  LSP. Item 5 covers config in depth.

**Build.**

- Git dependency (not on crates.io). Stable toolchain (`rust-toolchain.toml`).
- The workspace's `[patch.crates-io] backtrace` (root `Cargo.toml`) is not inherited by a consumer workspace. **Uncertain**
  whether it is needed.
- Default feature `third-party-stubs` bundles stubs.

## Probes run

All probes ran in `<scratchpad>/item2-pyrefly-probe-q7x/`, using
pyrefly 1.5.2 (`scratchpad/tools/bin/pyrefly lsp`) through `checker-spike/fixtures/lsp/lspclient.py`. Scripts are in
`scripts/probe*.py`.

**Fixture.** `pkg/a.py` holds:

- dataclasses `Base(field)` and `Model(Base)(name)`;
- `Plain.__init__(size, *, tag)`;
- overloaded `pick(x, *, mode)` / `pick(x, *, kind)`;
- `f(alpha, /, beta, *args, gamma, **kw)`.

`pkg/b.py` re-exports `Model` and `P` with `__all__`. `pkg/c.py` imports `Model as M`, uses `pkg.a as amod`, has a
forward reference `"M"`, an untyped parameter, an `Any` parameter and `reveal_type`. `pkg/k.py` has a subclass with an
inherited `__init__`, a `**kw` keyword, the second overload, and `__call__`. `pyproject.toml` has `[tool.pyrefly] preset = "default"`.

**Results.**

1. Definition (pyrefly `goto_definition` semantics):
   - Correct: names, aliases, imports, the `__all__` entry, the forward reference, and members with a typed receiver
     (all to `a.py:11:7` / `12:5`). The untyped receiver `p.name` gives `[]`.
   - `M(` (dataclass) goes to the class.
   - `P(` goes to `__init__` (`a.py:16:9`), whereas pyright would give the class.
   - Keywords: `name` → field (correct), `tag` / `beta` / `gamma` → parameters (correct), `mode` → overload 1 (correct).
   - Inherited `field=` → `Model` class name (wrong).
   - Inherited `tag=` via `Sub` → `Sub` (wrong).
   - `delta=` into `**kw` → function `f` (wrong).
   - `kind=` (overload 2) → overload 1's name (wrong).
   - `Called()(depth=)` → nothing; `h(depth=)` → variable `h`.
2. Declaration at `M` gives the local alias `c.py:2:28` (first hop only). Type definition of `u` gives `Model`.
3. Hover: untyped parameter `Unknown`, `Any` parameter `Any`, `r: pkg.a.Model`. A callee hover shows the constructor
   signature.
4. References:
   - `Model.name` → 3 member uses, but **not** `name=` in `M(name=...)`;
   - `Base.field` → `[]`;
   - `Plain.__init__`'s `tag` → `[]`;
   - `f`'s `gamma` → the keyword (function parameters work).
5. Pull diagnostics (`textDocument/diagnostic`) answer although `diagnosticProvider` is `null`. A file never opened
   gives `[]`. `reveal_type` without an import gives `unimported-directive` (severity 1) plus `reveal-type` (severity 3,
   `revealed type: Literal['__la_probe_sentinel__']`).
6. In-memory: an edit of the open file itself shows its new errors (`bad-assignment`, `missing-attribute`). A file not
   on disk opened via `didOpen` is checked against disk modules. An in-memory rename of a field in `a.py` is **not**
   seen by the open importer `c.py` (no error, hover unchanged).
7. `pyrefly check` with the config reports `bad-assignment` and `unimported-directive`.

**Incident.** My first probe directory (`scratchpad/item2probe/`) was overwritten mid-run by a parallel agent. A run there
lost the `[tool.pyrefly]` config and showed `basic`-preset behaviour. All results above come from re-runs in the
uniquely named directory.
