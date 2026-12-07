//! The export request: occurrences of names in files, position facts and the facts they lead to, as
//! `pyright_export.cjs` computes them.

use std::collections::{HashMap, HashSet, VecDeque};

use ruff_db::files::{File, FilePath};
use ruff_db::parsed::{ParsedModuleRef, parsed_module};
use ruff_python_ast::find_node::covering_node;
use ruff_python_ast::visitor::source_order::{self, SourceOrderVisitor};
use ruff_python_ast::{self as ast, AnyNodeRef, Expr, Stmt, StringFlags};
use ruff_text_size::{Ranged, TextRange, TextSize};
use serde_json::{Value, json};
use ty_project::ProjectDatabase;
use ty_python_core::ProgramFile;
use ty_python_core::definition::{Definition, DefinitionKind};
use ty_python_semantic::types::ide_support::{call_signature_details, type_hierarchy_mro};
use ty_python_semantic::types::{DynamicType, Type};
use ty_python_semantic::{Db as _, HasType, ImportAliasResolution, SemanticModel, definitions_for_name};

use crate::{location, offset_of, path_of, position_of};

const VERDICTS: [&str; 3] = ["Unknown", "Any", "Never"];

/// What an identifier at a position is, by its place in the syntax tree.
enum Site<'a> {
    Name(&'a ast::ExprName),
    Member(&'a ast::ExprAttribute),
    Keyword(Option<&'a ast::ExprCall>),
    Import,
    Alias,
    Module,
    Class(&'a ast::StmtClassDef),
    Function(&'a ast::StmtFunctionDef),
    Parameter(&'a ast::Parameter, Option<&'a ast::StmtFunctionDef>),
    Other,
}

/// The identifier starting at `offset` and its site, with the nearest enclosing call when it is that call's callee.
fn site_at(parsed: &ParsedModuleRef, offset: TextSize) -> Option<(Site<'_>, Option<&ast::ExprCall>)> {
    let root = AnyNodeRef::from(parsed.syntax());
    if !root.range().contains(offset) {
        return None;
    }
    let covering = covering_node(root, TextRange::at(offset, TextSize::new(1)));
    let node = covering.node();
    let ancestors: Vec<AnyNodeRef> = covering.ancestors().collect();
    let parent = ancestors.get(1).copied();
    let grand = ancestors.get(2).copied();
    // A component of a dotted module name starts inside its identifier.
    if let AnyNodeRef::Identifier(id) = node {
        let dotted = match parent {
            Some(AnyNodeRef::StmtImportFrom(_)) => true,
            Some(AnyNodeRef::Alias(alias)) => {
                alias.name.range == id.range && !matches!(grand, Some(AnyNodeRef::StmtImportFrom(_)))
            }
            _ => false,
        };
        if dotted {
            return Some((Site::Module, None));
        }
    }
    if node.start() != offset {
        return None;
    }
    let call_of = |callee: AnyNodeRef| match ancestors.iter().find(|n| matches!(n, AnyNodeRef::ExprCall(_))) {
        Some(AnyNodeRef::ExprCall(call)) if call.func.range() == callee.range() => Some(*call),
        _ => None,
    };
    let site = match (node, parent) {
        (AnyNodeRef::ExprName(name), _) => return Some((Site::Name(name), call_of(node))),
        (AnyNodeRef::Identifier(id), Some(AnyNodeRef::ExprAttribute(attr))) if attr.attr.range == id.range => {
            return Some((Site::Member(attr), call_of(AnyNodeRef::ExprAttribute(attr))));
        }
        (AnyNodeRef::Identifier(_), Some(AnyNodeRef::Keyword(_))) => {
            let call = ancestors.iter().skip(2).take(2).find_map(|n| match n {
                AnyNodeRef::ExprCall(call) => Some(*call),
                _ => None,
            });
            return Some((Site::Keyword(call), None));
        }
        (AnyNodeRef::Identifier(id), Some(AnyNodeRef::Alias(alias))) => {
            let in_from = matches!(grand, Some(AnyNodeRef::StmtImportFrom(_)));
            if alias.asname.as_ref().is_some_and(|a| a.range == id.range) {
                Site::Alias
            } else if in_from {
                Site::Import
            } else {
                Site::Module
            }
        }
        (AnyNodeRef::Identifier(_), Some(AnyNodeRef::StmtImportFrom(_))) => Site::Module,
        (AnyNodeRef::Identifier(id), Some(AnyNodeRef::StmtClassDef(class))) if class.name.range == id.range => {
            Site::Class(class)
        }
        (AnyNodeRef::Identifier(id), Some(AnyNodeRef::StmtFunctionDef(function))) if function.name.range == id.range => {
            Site::Function(function)
        }
        (AnyNodeRef::Identifier(_), Some(AnyNodeRef::Parameter(parameter))) => {
            let function = ancestors.iter().find_map(|n| match n {
                AnyNodeRef::StmtFunctionDef(f) => Some(*f),
                _ => None,
            });
            Site::Parameter(parameter, function)
        }
        _ => Site::Other,
    };
    Some((site, None))
}

fn type_verdict(db: &ProjectDatabase, ty: Type) -> Option<&'static str> {
    let members: Vec<Type> = match ty.as_union() {
        Some(union) => union.elements(db).to_vec(),
        None => vec![ty],
    };
    let found: HashSet<&str> = members
        .iter()
        .filter_map(|t| {
            if t.is_unknown() {
                Some("Unknown")
            } else if matches!(t, Type::Dynamic(DynamicType::Any)) {
                Some("Any")
            } else if matches!(t, Type::Never) {
                Some("Never")
            } else {
                None
            }
        })
        .collect();
    VERDICTS.into_iter().find(|v| found.contains(v))
}

/// The ranges of `__all__`'s string entries spelling one of `names`, at module level.
fn dunder_all_entries<'a>(module: &'a ast::ModModule, names: &HashSet<String>) -> Vec<&'a ast::StringLiteral> {
    fn is_all(expr: &Expr) -> bool {
        matches!(expr, Expr::Name(n) if n.id.as_str() == "__all__")
    }
    fn strings(expr: &Expr) -> Vec<&ast::StringLiteral> {
        match expr {
            Expr::List(ast::ExprList { elts, .. }) | Expr::Tuple(ast::ExprTuple { elts, .. }) => {
                elts.iter().flat_map(strings).collect()
            }
            Expr::StringLiteral(s) if s.value.is_implicit_concatenated() => vec![],
            Expr::StringLiteral(s) => s.value.iter().collect(),
            _ => vec![],
        }
    }
    let mut out = Vec::new();
    for stmt in &module.body {
        let found = match stmt {
            Stmt::Assign(a) if a.targets.iter().any(is_all) => strings(&a.value),
            Stmt::AnnAssign(a) if is_all(&a.target) => a.value.as_deref().map(strings).unwrap_or_default(),
            Stmt::AugAssign(a) if is_all(&a.target) => strings(&a.value),
            Stmt::Expr(e) => match &*e.value {
                Expr::Call(call) => match &*call.func {
                    Expr::Attribute(attr) if is_all(&attr.value) && matches!(attr.attr.as_str(), "extend" | "append") => {
                        call.arguments.args.iter().flat_map(strings).collect()
                    }
                    _ => vec![],
                },
                _ => vec![],
            },
            _ => vec![],
        };
        out.extend(found.into_iter().filter(|s| names.contains(&*s.value)));
    }
    out
}

/// The starts of identifiers spelling one of `names`, and the string literals that may be annotations.
struct Collect<'a, 'n> {
    names: &'n HashSet<String>,
    starts: Vec<(TextSize, String)>,
    strings: Vec<&'a ast::ExprStringLiteral>,
}

impl<'a> SourceOrderVisitor<'a> for Collect<'a, '_> {
    fn visit_expr(&mut self, expr: &'a Expr) {
        match expr {
            Expr::Name(name) if self.names.contains(name.id.as_str()) => {
                self.starts.push((name.start(), name.id.to_string()));
            }
            Expr::StringLiteral(s) => self.strings.push(s),
            _ => {}
        }
        source_order::walk_expr(self, expr);
    }

    fn visit_identifier(&mut self, id: &'a ast::Identifier) {
        let mut at = id.start();
        for part in id.as_str().split('.') {
            if self.names.contains(part) {
                self.starts.push((at, part.to_owned()));
            }
            at += TextSize::of(part) + TextSize::of(".");
        }
    }
}

pub struct Exporter<'db> {
    db: &'db ProjectDatabase,
    workspace: &'db ruff_db::system::SystemPath,
    members: Vec<String>,
    definitions: HashMap<(File, TextSize), Vec<Value>>,
    followed_at: HashSet<(File, TextSize)>,
    fact_at: HashSet<(File, TextSize)>,
    followed: Vec<Value>,
}

impl<'db> Exporter<'db> {
    pub fn new(db: &'db ProjectDatabase, workspace: &'db ruff_db::system::SystemPath) -> Self {
        Self {
            db,
            workspace,
            members: Vec::new(),
            definitions: HashMap::new(),
            followed_at: HashSet::new(),
            fact_at: HashSet::new(),
            followed: Vec::new(),
        }
    }

    fn pf(&self, file: File) -> ProgramFile<'db> {
        self.db.program_file(file)
    }

    fn parsed(&self, file: File) -> ParsedModuleRef {
        parsed_module(self.db, self.pf(file).python_file(self.db)).load(self.db)
    }

    fn model(&self, file: File) -> SemanticModel<'db> {
        SemanticModel::new(self.db, self.pf(file))
    }

    fn locations(&self, targets: impl IntoIterator<Item = (File, TextRange)>) -> Vec<Value> {
        targets.into_iter().filter_map(|(file, range)| location(self.db, file, self.name_range(file, range))).collect()
    }

    /// A target's name span: an attribute target (`self.x`) narrowed to its last name, as the contract's
    /// declarations are the name a declaration binds.
    fn name_range(&self, file: File, range: TextRange) -> TextRange {
        let text = ruff_db::source::source_text(self.db, file);
        let Some(slice) = text.as_str().get(range.start().to_usize()..range.end().to_usize()) else { return range };
        // A `*args` or `**kwargs` parameter spans its stars, as basedpyright's does.
        let before = &text.as_str()[..range.start().to_usize()];
        let stars = before.len() - before.trim_end_matches('*').len();
        if stars > 0 && stars <= 2 && self.is_variadic_parameter(file, range) {
            return TextRange::new(range.start() - TextSize::try_from(stars).unwrap_or_default(), range.end());
        }
        match slice.rfind('.') {
            Some(dot) if slice[dot + 1..].chars().all(|c| c.is_alphanumeric() || c == '_') && dot + 1 < slice.len() => {
                TextRange::new(range.start() + TextSize::try_from(dot + 1).unwrap_or_default(), range.end())
            }
            _ => range,
        }
    }

    /// The definitions at `offset`, as the definition request finds them.
    pub fn definition(&mut self, file: File, offset: TextSize) -> Vec<Value> {
        if let Some(found) = self.definitions.get(&(file, offset)) {
            return found.clone();
        }
        let mut targets = ty_ide::goto_definition(self.db, self.pf(file), offset)
            .map(|found| found.into_iter().map(|t| (t.file(), t.focus_range())).collect::<Vec<_>>())
            .unwrap_or_default();
        // ty maps a library stub to its source; basedpyright's definitions stay in the stub, as ty's declarations do.
        if targets.iter().any(|(f, _)| !self.is_user_file(*f) && !self.is_stub(*f)) {
            targets = ty_ide::goto_declaration(self.db, self.pf(file), offset)
                .map(|found| found.into_iter().map(|t| (t.file(), t.focus_range())).collect::<Vec<_>>())
                .unwrap_or(targets);
        }
        // A keyword ty does not link (one a `**kwargs` parameter takes) is defined by the parameter that binds it.
        if targets.is_empty() {
            targets = self.keyword_parameters(file, offset);
        }
        // An import ty cannot resolve ends at its own binding; basedpyright's definition is then empty.
        targets.retain(|(f, range)| !self.is_import_alias(*f, *range));
        // At a callee, ty adds the `__call__` overloads of a called instance; the definition is the name's own.
        let callee = matches!(site_at(&self.parsed(file), offset), Some((_, Some(_))));
        if callee {
            targets.retain(|(f, range)| {
                let text = ruff_db::source::source_text(self.db, *f);
                text.as_str().get(range.start().to_usize()..range.end().to_usize()) != Some("__call__")
            });
        }
        let found = self.locations(targets);
        self.definitions.insert((file, offset), found.clone());
        found
    }

    fn type_definition(&self, file: File, offset: TextSize) -> Vec<Value> {
        let targets = ty_ide::goto_type_definition(self.db, self.pf(file), offset)
            .map(|found| found.into_iter().map(|t| (t.file(), t.focus_range())).collect::<Vec<_>>())
            .unwrap_or_default();
        self.locations(targets)
    }

    fn expr_verdict(&self, model: &SemanticModel<'db>, expr: &Expr) -> Option<&'static str> {
        expr.inferred_type(model).and_then(|ty| type_verdict(self.db, ty))
    }

    /// The hover verdict at `offset`: of the name, member access or parameter there.
    fn verdict(&self, file: File, offset: TextSize) -> Option<&'static str> {
        let parsed = self.parsed(file);
        let model = self.model(file);
        let (site, _) = site_at(&parsed, offset)?;
        let ty = match site {
            Site::Name(name) => name.inferred_type(&model),
            Site::Member(attr) => attr.inferred_type(&model),
            Site::Parameter(parameter, _) => parameter.inferred_type(&model),
            _ => None,
        }?;
        type_verdict(self.db, ty)
    }

    /// The receiver verdict of a member access, as `access()` in the exporter.
    fn access(&mut self, file: File, attr: &ast::ExprAttribute) -> Option<&'static str> {
        let model = self.model(file);
        let receiver = &*attr.value;
        if matches!(receiver, Expr::Name(_) | Expr::Attribute(_)) {
            return self.expr_verdict(&model, receiver);
        }
        let Some(kind) = self.expr_verdict(&model, &Expr::Attribute(attr.clone())) else {
            return (self.expr_verdict(&model, receiver) == Some("Never")).then_some("Never");
        };
        let declared = self.definition(file, attr.attr.start()).iter().any(|d| self.verdict_at_location(d).is_some());
        if declared { None } else { Some(kind) }
    }

    fn verdict_at_location(&self, location: &Value) -> Option<&'static str> {
        let path = location.get("path")?.as_str()?;
        let file = ruff_db::files::system_path_to_file(self.db, ruff_db::system::SystemPath::new(path)).ok()?;
        let offset = offset_of(self.db, file, location.get("range")?.get("start")?).ok()?;
        self.verdict(file, offset)
    }

    /// The module-global bindings of `name` in `file`, at the end of its scope.
    fn globals(&self, file: File, name: &str) -> Vec<Definition<'db>> {
        let scope = ty_python_core::global_scope(self.db, self.pf(file));
        let Some(symbol) = ty_python_core::place_table(self.db, scope).symbol_id(name) else { return vec![] };
        ty_python_core::use_def_map(self.db, scope)
            .reachable_symbol_bindings(symbol)
            .filter_map(|b| b.binding.definition())
            .collect()
    }

    /// The `from M import X [as Y]` bindings `start` passes through, in order, each as the name it binds.
    fn bindings(&self, start: Vec<Definition<'db>>) -> Vec<Value> {
        let mut out = Vec::new();
        let mut seen = HashSet::new();
        let mut frontier: VecDeque<Definition<'db>> = start.into();
        while let Some(definition) = frontier.pop_front() {
            let DefinitionKind::ImportFrom(import) = definition.kind(self.db) else { continue };
            let file = definition.file(self.db);
            let parsed = parsed_module(self.db, definition.python_file(self.db)).load(self.db);
            let alias = import.alias(&parsed);
            let bound = alias.asname.as_ref().unwrap_or(&alias.name).range;
            if !seen.insert((file, bound)) {
                continue;
            }
            out.extend(location(self.db, file, bound));
            let Some(module) = import.import(&parsed).module.as_ref() else { continue };
            let last = module.as_str().rfind('.').map_or(0, |i| i + 1);
            let at = module.start() + TextSize::try_from(last).unwrap_or_default();
            let Some(target) = ty_ide::goto_definition(self.db, self.pf(file), at)
                .and_then(|found| found.into_iter().next())
                .map(|t| t.file())
            else {
                continue;
            };
            frontier.extend(self.globals(target, alias.name.as_str()));
        }
        out
    }

    /// The bindings of a name read in `file`: its module-global import bindings.
    fn name_bindings(&self, file: File, name: &str) -> Vec<Value> {
        self.bindings(self.globals(file, name))
    }

    /// The bindings of the import binding `name` at `start` itself.
    fn import_bindings(&self, file: File, parsed: &ParsedModuleRef, name: &str, start: TextSize) -> Vec<Value> {
        let own = self
            .globals(file, name)
            .into_iter()
            .filter(|definition| match definition.kind(self.db) {
                DefinitionKind::ImportFrom(import) => {
                    let alias = import.alias(parsed);
                    alias.asname.as_ref().unwrap_or(&alias.name).start() == start
                }
                _ => false,
            })
            .collect();
        self.bindings(own)
    }

    fn occurrences(&mut self, file: File, path: &str, names: &HashSet<String>, out: &mut Vec<Value>) {
        let parsed = self.parsed(file);
        let model = self.model(file);
        let mut collect = Collect { names, starts: Vec::new(), strings: Vec::new() };
        collect.visit_body(&parsed.syntax().body);
        let mut starts = collect.starts;
        starts.sort();
        starts.dedup();
        for (start, name) in starts {
            let Some((site, _)) = site_at(&parsed, start) else { continue };
            let (kind, receiver, bindings) = match site {
                Site::Name(_) => ("name", None, self.name_bindings(file, &name)),
                Site::Member(attr) => ("member", self.access(file, attr), vec![]),
                Site::Keyword(_) => ("keyword", None, vec![]),
                Site::Import => ("import", None, self.import_bindings(file, &parsed, &name, start)),
                Site::Alias => ("alias", None, self.import_bindings(file, &parsed, &name, start)),
                Site::Module => ("module", None, vec![]),
                Site::Class(_) | Site::Function(_) | Site::Parameter(..) | Site::Other => ("name", None, vec![]),
            };
            out.push(self.occurrence(file, path, start, &name, kind, bindings, receiver));
        }
        for string in collect.strings {
            let Some((sub, _)) = model.enter_string_annotation(string) else { continue };
            struct Names<'b, 'n> {
                names: &'n HashSet<String>,
                found: Vec<&'b ast::ExprName>,
            }
            impl<'b> SourceOrderVisitor<'b> for Names<'b, '_> {
                fn visit_expr(&mut self, expr: &'b Expr) {
                    if let Expr::Name(name) = expr
                        && self.names.contains(name.id.as_str())
                    {
                        self.found.push(name);
                    }
                    source_order::walk_expr(self, expr);
                }
            }
            let mut visit = Names { names, found: Vec::new() };
            visit.visit_expr(sub.expr());
            let names_found = visit.found;
            for found in names_found {
                let bindings = self.name_bindings(file, found.id.as_str());
                out.push(self.occurrence(file, path, found.start(), found.id.as_str(), "forward-reference", bindings, None));
            }
        }
        for entry in dunder_all_entries(parsed.syntax(), names) {
            let opener = entry.flags.opener_len();
            let closer = entry.flags.closer_len();
            let range = TextRange::new(entry.start() + opener, entry.end() - closer);
            let name = entry.value.to_string();
            let root = AnyNodeRef::from(parsed.syntax());
            let declarations: Vec<Value> = definitions_for_name(&model, &name, root, ImportAliasResolution::ResolveAliases)
                .iter()
                .map(|d| d.focus_range(self.db))
                .filter_map(|r| location(self.db, r.file(), r.range()))
                .collect();
            let bindings = self.name_bindings(file, &name);
            out.push(json!({
                "path": path, "range": crate::range_of(self.db, file, range), "name": name, "kind": "all-entry",
                "declarations": declarations, "bindings": bindings, "receiver": null,
            }));
        }
    }

    #[expect(clippy::too_many_arguments)]
    fn occurrence(
        &mut self,
        file: File,
        path: &str,
        start: TextSize,
        name: &str,
        kind: &str,
        bindings: Vec<Value>,
        receiver: Option<&str>,
    ) -> Value {
        let range = TextRange::at(start, TextSize::of(name));
        json!({
            "path": path, "range": crate::range_of(self.db, file, range), "name": name, "kind": kind,
            "declarations": self.definition(file, start), "bindings": bindings, "receiver": receiver,
        })
    }

    /// The call whose keyword or callee `offset` names: its alternatives' keyword names and the callee's verdict.
    fn signature(&self, file: File, offset: TextSize) -> Value {
        let parsed = self.parsed(file);
        let model = self.model(file);
        let call = match site_at(&parsed, offset) {
            Some((Site::Keyword(call), _)) => call,
            Some((_, call)) => call,
            None => None,
        };
        let Some(call) = call else { return json!({"alternatives": [], "callee": null}) };
        let alternatives: Vec<Vec<String>> = call_signature_details(&model, call)
            .into_iter()
            .map(|details| {
                details
                    .parameters
                    .into_iter()
                    .filter(|p| !p.is_positional_only && !p.is_variadic && !p.is_keyword_variadic)
                    .map(|p| p.name)
                    .collect()
            })
            .collect();
        json!({"alternatives": alternatives, "callee": self.expr_verdict(&model, &call.func)})
    }

    /// For a keyword no parameter names, each callable alternative taking it into `**kwargs`, by its name (as
    /// basedpyright defines such a keyword).
    fn keyword_parameters(&self, file: File, offset: TextSize) -> Vec<(File, TextRange)> {
        let parsed = self.parsed(file);
        let Some((Site::Keyword(Some(call)), _)) = site_at(&parsed, offset) else { return vec![] };
        let Some(name) = call.arguments.keywords.iter().find_map(|k| k.arg.as_ref().filter(|a| a.start() == offset))
        else {
            return vec![];
        };
        let model = self.model(file);
        let mut out = Vec::new();
        for details in call_signature_details(&model, call) {
            if details.parameters.iter().any(|p| p.name == name.as_str() && !p.is_positional_only) {
                continue;
            }
            let Some(definition) = details.definition else { continue };
            let DefinitionKind::Function(function) = definition.kind(self.db) else { continue };
            let def_parsed = parsed_module(self.db, definition.python_file(self.db)).load(self.db);
            let node = function.node(&def_parsed);
            if node.parameters.kwarg.is_some() {
                out.push((definition.file(self.db), node.name.range));
            }
        }
        out
    }

    fn is_variadic_parameter(&self, file: File, range: TextRange) -> bool {
        let parsed = self.parsed(file);
        let root = AnyNodeRef::from(parsed.syntax());
        if range.is_empty() || !root.range().contains_range(range) {
            return false;
        }
        covering_node(root, range).ancestors().any(|n| match n {
            AnyNodeRef::Parameters(p) => {
                p.vararg.as_ref().is_some_and(|v| v.name.range == range)
                    || p.kwarg.as_ref().is_some_and(|k| k.name.range == range)
            }
            _ => false,
        })
    }

    /// Whether `range` is the name an import statement binds (`from m import x`, `import a as b`).
    fn is_import_alias(&self, file: File, range: TextRange) -> bool {
        let parsed = self.parsed(file);
        let root = AnyNodeRef::from(parsed.syntax());
        if range.is_empty() || !root.range().contains_range(range) {
            return false;
        }
        let covering = covering_node(root, range);
        let ancestors: Vec<AnyNodeRef> = covering.ancestors().collect();
        matches!((ancestors.first(), ancestors.get(1)), (Some(AnyNodeRef::Identifier(id)), Some(AnyNodeRef::Alias(_))) if id.range == range)
    }

    fn is_stub(&self, file: File) -> bool {
        match file.path(self.db) {
            FilePath::System(path) => path.extension() == Some("pyi"),
            FilePath::Vendored(_) => true,
            FilePath::SystemVirtual(_) => false,
        }
    }

    fn is_user_file(&self, file: File) -> bool {
        match file.path(self.db) {
            FilePath::System(path) => {
                path.starts_with(self.workspace)
                    && !path.components().any(|c| matches!(c.as_str(), ".venv" | "site-packages"))
            }
            _ => false,
        }
    }

    /// The class's MRO, each class by its name, and the requested members an outside class of it declares.
    fn class_facts(&self, file: File, offset: TextSize) -> Value {
        let parsed = self.parsed(file);
        let model = self.model(file);
        let Some((Site::Class(class), _)) = site_at(&parsed, offset) else { return json!({"mro": [], "members": []}) };
        let Some(ty) = class.inferred_type(&model) else { return json!({"mro": [], "members": []}) };
        let env = model.program_environment();
        let mut mro = Vec::new();
        let mut members: Vec<String> = Vec::new();
        for ancestor in type_hierarchy_mro(self.db, &env, ty) {
            let ancestor_file = ancestor.file.file(self.db);
            mro.extend(location(self.db, ancestor_file, ancestor.selection_range));
            if self.is_user_file(ancestor_file) {
                continue;
            }
            let ancestor_parsed = self.parsed(ancestor_file);
            for name in class_members(&ancestor_parsed, ancestor.selection_range) {
                if self.members.contains(&name) && !members.contains(&name) {
                    members.push(name);
                }
            }
        }
        json!({"mro": mro, "members": members})
    }

    fn answer(&mut self, file: File, path: &str, position: &Value, kinds: &[String]) -> Value {
        let offset = offset_of(self.db, file, position).unwrap_or_default();
        let mut answer = json!({"path": path, "position": position});
        let mut reached = Vec::new();
        for kind in kinds {
            let value = match kind.as_str() {
                "definition" => {
                    let found = self.definition(file, offset);
                    reached.extend(found.clone());
                    Value::Array(found)
                }
                "typeDefinition" => {
                    let found = self.type_definition(file, offset);
                    reached.extend(found.clone());
                    Value::Array(found)
                }
                "verdict" => json!(self.verdict(file, offset)),
                "class" => self.class_facts(file, offset),
                "signature" => self.signature(file, offset),
                "access" => {
                    let parsed = self.parsed(file);
                    match site_at(&parsed, offset) {
                        Some((Site::Member(attr), _)) => json!(self.access(file, attr)),
                        _ => Value::Null,
                    }
                }
                _ => continue,
            };
            answer[kind.as_str()] = value;
        }
        for found in reached {
            self.follow(&found);
        }
        answer
    }

    /// A definition fact the export adds on its own, once per position.
    fn fact(&mut self, file: File, offset: TextSize) {
        if !self.fact_at.insert((file, offset)) {
            return;
        }
        let Some(path) = path_of(self.db, file) else { return };
        let position = position_of(self.db, file, offset);
        let answer = self.answer(file, &path, &position, &["definition".to_owned()]);
        self.followed.push(answer);
    }

    /// The definitions the rules ask about next, from a definition landing on a class, function or parameter in
    /// user code.
    fn follow(&mut self, location: &Value) {
        let Some(path) = location.get("path").and_then(Value::as_str) else { return };
        let Ok(file) = ruff_db::files::system_path_to_file(self.db, ruff_db::system::SystemPath::new(path)) else { return };
        let Some(start) = location.get("range").and_then(|r| r.get("start")) else { return };
        let Ok(offset) = offset_of(self.db, file, start) else { return };
        if !self.followed_at.insert((file, offset)) || !self.is_user_file(file) {
            return;
        }
        let parsed = self.parsed(file);
        let mut names: Vec<TextSize> = Vec::new();
        match site_at(&parsed, offset) {
            Some((Site::Class(class), _)) => {
                if let Some(arguments) = &class.arguments {
                    for base in &arguments.args {
                        if !matches!(base, Expr::Starred(_)) {
                            names.extend(follow_name(base));
                        }
                    }
                }
                for statement in &class.body {
                    if let Stmt::AnnAssign(assign) = statement {
                        follow_names(&assign.annotation, &mut names);
                    }
                }
            }
            Some((Site::Function(function), _)) | Some((Site::Parameter(_, Some(function)), _)) => {
                for decorator in &function.decorator_list {
                    names.extend(follow_name(&decorator.expression));
                }
                for parameter in function.parameters.iter() {
                    if let Some(annotation) = parameter.annotation() {
                        follow_names(annotation, &mut names);
                    }
                }
            }
            _ => {}
        }
        for name in names {
            self.fact(file, name);
        }
    }

    pub fn run(mut self, params: &Value) -> Result<Value, String> {
        let names: HashSet<String> = params
            .get("names")
            .and_then(Value::as_array)
            .map(|a| a.iter().filter_map(Value::as_str).map(str::to_owned).collect())
            .unwrap_or_default();
        self.members = params
            .get("members")
            .and_then(Value::as_array)
            .map(|a| a.iter().filter_map(Value::as_str).map(str::to_owned).collect())
            .unwrap_or_default();
        let mut occurrences = Vec::new();
        if !names.is_empty() {
            for path in params.get("files").and_then(Value::as_array).into_iter().flatten().filter_map(Value::as_str) {
                let file = ruff_db::files::system_path_to_file(self.db, ruff_db::system::SystemPath::new(path))
                    .map_err(|e| format!("{path}: {e}"))?;
                self.occurrences(file, path, &names, &mut occurrences);
            }
        }
        let mut answers = Vec::new();
        for fact in params.get("facts").and_then(Value::as_array).into_iter().flatten() {
            let path = fact.get("path").and_then(Value::as_str).ok_or("fact without a path")?;
            let file = ruff_db::files::system_path_to_file(self.db, ruff_db::system::SystemPath::new(path))
                .map_err(|e| format!("{path}: {e}"))?;
            let position = fact.get("position").ok_or("fact without a position")?;
            let kinds: Vec<String> = fact
                .get("kinds")
                .and_then(Value::as_array)
                .map(|a| a.iter().filter_map(Value::as_str).map(str::to_owned).collect())
                .unwrap_or_default();
            answers.push(self.answer(file, path, position, &kinds));
        }
        Ok(json!({"occurrences": occurrences, "answers": answers, "followed": self.followed}))
    }
}

/// The member names a class body declares: its functions, classes and assigned or annotated names.
fn class_members(parsed: &ParsedModuleRef, name_range: TextRange) -> Vec<String> {
    let covering = covering_node(AnyNodeRef::from(parsed.syntax()), name_range);
    let Some(class) = covering.ancestors().find_map(|n| match n {
        AnyNodeRef::StmtClassDef(c) if c.name.range == name_range => Some(c),
        _ => None,
    }) else {
        return vec![];
    };
    let mut out = Vec::new();
    for statement in &class.body {
        match statement {
            Stmt::FunctionDef(f) => out.push(f.name.to_string()),
            Stmt::ClassDef(c) => out.push(c.name.to_string()),
            Stmt::AnnAssign(a) => out.extend(a.target.as_name_expr().map(|n| n.id.to_string())),
            Stmt::Assign(a) => out.extend(a.targets.iter().filter_map(|t| t.as_name_expr()).map(|n| n.id.to_string())),
            _ => {}
        }
    }
    out
}

/// The name a base, decorator or subscripted annotation is reached by.
fn follow_name(expr: &Expr) -> Option<TextSize> {
    let target = match expr {
        Expr::Subscript(subscript) => &*subscript.value,
        other => other,
    };
    match target {
        Expr::Name(name) => Some(name.start()),
        Expr::Attribute(attr) => Some(attr.attr.start()),
        _ => None,
    }
}

/// Every name an annotation is made of; an attribute chain by each of its names.
fn follow_names(expr: &Expr, out: &mut Vec<TextSize>) {
    struct Visit<'o> {
        out: &'o mut Vec<TextSize>,
    }
    impl<'a> SourceOrderVisitor<'a> for Visit<'_> {
        fn visit_expr(&mut self, expr: &'a Expr) {
            match expr {
                Expr::Name(name) => self.out.push(name.start()),
                Expr::Attribute(attr) => {
                    self.visit_expr(&attr.value);
                    self.out.push(attr.attr.start());
                }
                _ => source_order::walk_expr(self, expr),
            }
        }
    }
    Visit { out }.visit_expr(expr);
}
