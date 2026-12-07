//! The export request over a Pyrefly transaction: occurrences of names in files, position facts and the facts they
//! lead to, as `pyright_export.cjs` computes them.

use std::collections::{HashMap, HashSet, VecDeque};
use std::path::{Path, PathBuf};
use std::sync::Arc;

use pyrefly::binding::binding::KeyClassMro;
use pyrefly::state::lsp::FindPreference;
use pyrefly::state::require::Require;
use pyrefly::state::state::Transaction;
use pyrefly_build::handle::Handle;
use pyrefly_python::module::Module;
use pyrefly_python::module_name::{ModuleName, ModuleNameWithKind};
use pyrefly_python::module_path::ModulePath;
use pyrefly_types::callable::{Param, Params};
use pyrefly_types::class::Class;
use pyrefly_types::types::{AnyStyle, BoundMethodType, OverloadType, Type};
use ruff_python_ast::find_node::covering_node;
use ruff_python_ast::visitor::source_order::{self, SourceOrderVisitor};
use ruff_python_ast::{self as ast, AnyNodeRef, Expr, ModModule, Stmt, StringFlags};
use ruff_text_size::{Ranged, TextRange, TextSize};
use serde_json::{Value, json};
use starlark_map::Hashed;

use crate::{location, offset_of, path_of, position_of, range_of};

const VERDICTS: [&str; 3] = ["Unknown", "Any", "Never"];

enum Site<'a> {
    Name,
    Member(&'a ast::ExprAttribute),
    Keyword(Option<&'a ast::ExprCall>),
    Import,
    Alias,
    Module,
    Class(&'a ast::StmtClassDef),
    Function(&'a ast::StmtFunctionDef),
    Parameter(Option<&'a ast::StmtFunctionDef>),
    Other,
}

/// The identifier starting at `offset` and its site, with the call it is the callee of, if any.
fn site_at(module: &ModModule, offset: TextSize) -> Option<(Site<'_>, Option<&ast::ExprCall>)> {
    let root = AnyNodeRef::from(module);
    if !root.range().contains(offset) {
        return None;
    }
    let covering = covering_node(root, TextRange::at(offset, TextSize::new(1)));
    let node = covering.node();
    let ancestors: Vec<AnyNodeRef> = covering.ancestors().collect();
    let parent = ancestors.get(1).copied();
    let grand = ancestors.get(2).copied();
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
    let call_of = |callee: TextRange| match ancestors.iter().find(|n| matches!(n, AnyNodeRef::ExprCall(_))) {
        Some(AnyNodeRef::ExprCall(call)) if call.func.range() == callee => Some(*call),
        _ => None,
    };
    let site = match (node, parent) {
        (AnyNodeRef::ExprName(name), _) => return Some((Site::Name, call_of(name.range))),
        (AnyNodeRef::Identifier(id), Some(AnyNodeRef::ExprAttribute(attr))) if attr.attr.range == id.range => {
            return Some((Site::Member(attr), call_of(attr.range)));
        }
        (AnyNodeRef::Identifier(_), Some(AnyNodeRef::Keyword(_))) => {
            let call = ancestors.iter().skip(2).take(2).find_map(|n| match n {
                AnyNodeRef::ExprCall(call) => Some(*call),
                _ => None,
            });
            return Some((Site::Keyword(call), None));
        }
        (AnyNodeRef::Identifier(id), Some(AnyNodeRef::Alias(alias))) => {
            if alias.asname.as_ref().is_some_and(|a| a.range == id.range) {
                Site::Alias
            } else if matches!(grand, Some(AnyNodeRef::StmtImportFrom(_))) {
                Site::Import
            } else {
                Site::Module
            }
        }
        (AnyNodeRef::Identifier(id), Some(AnyNodeRef::StmtClassDef(class))) if class.name.range == id.range => {
            Site::Class(class)
        }
        (AnyNodeRef::Identifier(id), Some(AnyNodeRef::StmtFunctionDef(function))) if function.name.range == id.range => {
            Site::Function(function)
        }
        (AnyNodeRef::Identifier(_), Some(AnyNodeRef::Parameter(_))) => Site::Parameter(ancestors.iter().find_map(|n| {
            match n {
                AnyNodeRef::StmtFunctionDef(f) => Some(*f),
                _ => None,
            }
        })),
        _ => Site::Other,
    };
    Some((site, None))
}

fn type_verdict(ty: &Type) -> Option<&'static str> {
    let members: Vec<&Type> = match ty {
        Type::Union(union) => union.members.iter().collect(),
        other => vec![other],
    };
    let found: HashSet<&str> = members
        .iter()
        .filter_map(|t| match t {
            Type::Any(AnyStyle::Explicit) => Some("Any"),
            Type::Any(_) => Some("Unknown"),
            Type::Never(_) => Some("Never"),
            _ => None,
        })
        .collect();
    VERDICTS.into_iter().find(|v| found.contains(v))
}

/// The names a parameter list binds by keyword, its first parameter left out for a bound method.
fn keyword_names(params: &Params, bound: bool) -> Vec<String> {
    let Params::List(list) = params else { return vec![] };
    list.items()
        .iter()
        .skip(usize::from(bound))
        .filter_map(|p| match p {
            Param::Pos(name, ..) | Param::KwOnly(name, ..) => Some(name.to_string()),
            _ => None,
        })
        .collect()
}

/// One keyword-name list per callable alternative of `ty`: overloads, union members and bound methods.
fn alternatives(ty: &Type, bound: bool, out: &mut Vec<Vec<String>>) {
    match ty {
        Type::Function(f) => out.push(keyword_names(&f.signature.params, bound)),
        Type::Callable(c) => out.push(keyword_names(&c.params, bound)),
        Type::Overload(o) => {
            for signature in o.signatures.iter() {
                match signature {
                    OverloadType::Function(f) => out.push(keyword_names(&f.signature.params, bound)),
                    OverloadType::Forall(forall) => out.push(keyword_names(&forall.body.signature.params, bound)),
                }
            }
        }
        Type::BoundMethod(method) => match &method.func {
            BoundMethodType::Function(f) => out.push(keyword_names(&f.signature.params, true)),
            BoundMethodType::Forall(forall) => out.push(keyword_names(&forall.body.signature.params, true)),
            BoundMethodType::Overload(o) => alternatives(&Type::Overload(o.clone()), true, out),
        },
        Type::Forall(forall) => alternatives(&forall.body.clone().as_type(), bound, out),
        Type::Union(union) => {
            for member in &union.members {
                alternatives(member, bound, out);
            }
        }
        _ => out.push(vec![]),
    }
}

fn dunder_all_entries<'a>(module: &'a ModModule, names: &HashSet<String>) -> Vec<&'a ast::StringLiteral> {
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

impl<'a> Collect<'a, '_> {
    /// Every string literal of an annotation, as forward-reference candidates.
    fn annotation(&mut self, expr: &'a Expr) {
        struct Strings<'a, 'o> {
            out: &'o mut Vec<&'a ast::ExprStringLiteral>,
        }
        impl<'a> SourceOrderVisitor<'a> for Strings<'a, '_> {
            fn visit_expr(&mut self, expr: &'a Expr) {
                if let Expr::StringLiteral(s) = expr {
                    self.out.push(s);
                }
                source_order::walk_expr(self, expr);
            }
        }
        Strings { out: &mut self.strings }.visit_expr(expr);
    }
}

impl<'a> SourceOrderVisitor<'a> for Collect<'a, '_> {
    fn visit_expr(&mut self, expr: &'a Expr) {
        if let Expr::Name(name) = expr
            && self.names.contains(name.id.as_str())
        {
            self.starts.push((name.start(), name.id.to_string()));
        }
        source_order::walk_expr(self, expr);
    }

    fn visit_stmt(&mut self, stmt: &'a Stmt) {
        match stmt {
            Stmt::AnnAssign(assign) => self.annotation(&assign.annotation),
            Stmt::FunctionDef(function) => {
                for parameter in function.parameters.iter() {
                    if let Some(annotation) = parameter.annotation() {
                        self.annotation(annotation);
                    }
                }
                if let Some(returns) = &function.returns {
                    self.annotation(returns);
                }
            }
            _ => {}
        }
        source_order::walk_stmt(self, stmt);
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

/// The names of a string annotation, parsed as an expression at the string's content offset.
fn forward_names(string: &ast::ExprStringLiteral, names: &HashSet<String>) -> Vec<(TextSize, String)> {
    if string.value.is_implicit_concatenated() {
        return vec![];
    }
    let Some(part) = string.value.iter().next() else { return vec![] };
    if part.flags.prefix().is_raw() || part.flags.is_triple_quoted() {
        return vec![];
    }
    let content_start = part.start() + part.flags.opener_len();
    let Ok(parsed) = ruff_python_parser::parse_expression(&part.value) else { return vec![] };
    struct Names<'n> {
        names: &'n HashSet<String>,
        found: Vec<(TextSize, String)>,
    }
    impl<'a> SourceOrderVisitor<'a> for Names<'_> {
        fn visit_expr(&mut self, expr: &'a Expr) {
            if let Expr::Name(name) = expr
                && self.names.contains(name.id.as_str())
            {
                self.found.push((name.start(), name.id.to_string()));
            }
            source_order::walk_expr(self, expr);
        }
    }
    let mut visit = Names { names, found: Vec::new() };
    visit.visit_expr(parsed.expr());
    visit.found.into_iter().map(|(at, name)| (content_start + at, name)).collect()
}

pub struct Exporter<'t, 'a> {
    transaction: &'t mut Transaction<'a>,
    ready: HashSet<PathBuf>,
    workspace: &'t Path,
    members: Vec<String>,
    definitions: HashMap<(PathBuf, TextSize), Vec<Value>>,
    followed_at: HashSet<(PathBuf, TextSize)>,
    fact_at: HashSet<(PathBuf, TextSize)>,
    followed: Vec<Value>,
    asts: HashMap<PathBuf, Arc<ModModule>>,
}

impl<'t, 'a> Exporter<'t, 'a> {
    pub fn new(transaction: &'t mut Transaction<'a>, workspace: &'t Path) -> Self {
        Self {
            transaction,
            ready: HashSet::new(),
            workspace,
            members: Vec::new(),
            definitions: HashMap::new(),
            followed_at: HashSet::new(),
            fact_at: HashSet::new(),
            followed: Vec::new(),
            asts: HashMap::new(),
        }
    }

    /// The handle of the file at `path`, run to `Require::Everything` on this transaction once (queries reach files
    /// the request did not name: followed definitions, import hops, ancestors).
    fn handle(&mut self, path: &Path) -> Handle {
        let module_path = ModulePath::filesystem(path.to_owned());
        let handle = self
            .transaction
            .config_finder()
            .python_file(ModuleNameWithKind::guaranteed(ModuleName::unknown()), &module_path)
            .handle_from_module_path(module_path);
        if self.ready.insert(path.to_owned()) && self.transaction.get_ast(&handle).is_none() {
            self.transaction.run(std::slice::from_ref(&handle), Require::Everything, None);
        }
        handle
    }

    fn module(&self, handle: &Handle) -> Option<Module> {
        self.transaction.get_module_info(handle)
    }

    /// The module's syntax tree: the transaction's, else parsed from its text.
    fn ast(&mut self, handle: &Handle) -> Option<Arc<ModModule>> {
        let key = handle.path().as_path().to_owned();
        if let Some(found) = self.asts.get(&key) {
            return Some(found.clone());
        }
        let found = match self.transaction.get_ast(handle) {
            Some(ast) => ast,
            None => {
                let text = match self.module(handle) {
                    Some(module) => module.contents().to_string(),
                    None => std::fs::read_to_string(&key).ok()?,
                };
                Arc::new(ruff_python_parser::parse_module(&text).ok()?.into_syntax())
            }
        };
        self.asts.insert(key, found.clone());
        Some(found)
    }

    fn preference() -> FindPreference {
        let mut preference = FindPreference::default();
        preference.resolve_call_dunders = false;
        preference.prefer_pyi = false;
        preference
    }

    fn definition_items(&self, handle: &Handle, offset: TextSize) -> Vec<(Module, TextRange)> {
        match self.transaction.find_definition(handle, offset, Self::preference()) {
            Ok(items) => items.into_iter().map(|item| (item.module, item.definition_range)).collect(),
            Err(_) => vec![],
        }
    }

    pub fn definition(&mut self, handle: &Handle, offset: TextSize) -> Vec<Value> {
        let key = (handle.path().as_path().to_owned(), offset);
        if let Some(found) = self.definitions.get(&key) {
            return found.clone();
        }
        let keyword = self.ast(handle).and_then(|ast| match site_at(&ast, offset) {
            Some((Site::Keyword(Some(call)), _)) => Some((call.func.range(), keyword_at(call, offset)?)),
            _ => None,
        });
        let mut items = match keyword {
            Some((callee, name)) => self.keyword_declarations(handle, callee, &name),
            None => self.definition_items(handle, offset),
        };
        // An import Pyrefly cannot resolve ends at its own binding; basedpyright's definition is then empty.
        items.retain(|(module, range)| !self.is_import_alias(module, *range));
        let found: Vec<Value> = items.iter().filter_map(|(m, r)| location(m, *r)).collect();
        self.definitions.insert(key, found.clone());
        found
    }

    /// `class` and its ancestors in MRO order, `object` left out.
    fn mro(&mut self, handle: &Handle, class: &Class) -> Vec<Class> {
        let env = self.transaction.type_env(handle);
        let Some(path) = path_of(class.module(&env)) else { return vec![class.clone()] };
        let class_handle = self.handle(Path::new(&path));
        let Some(solutions) = self.transaction.get_solutions(&class_handle) else { return vec![class.clone()] };
        let mut out = vec![class.clone()];
        if let Some(mro) = solutions.get_hashed_opt(Hashed::new(&KeyClassMro(class.index()))) {
            out.extend(mro.ancestors_no_object().iter().map(|c| c.class_object().clone()));
        }
        out
    }

    /// The `def`s (module, name range) a callee type calls: functions, overloads, bound methods, union members, a
    /// class's `__init__` and an instance's `__call__`; a dataclass field standing for a synthesized parameter is
    /// returned as `Err` with its declaration.
    fn callee_defs(&mut self, handle: &Handle, ty: &Type, keyword: &str, out: &mut Vec<Result<(Module, TextRange), (Module, TextRange)>>) {
        let mut function = |f: &pyrefly_types::function::Function, out: &mut Vec<_>| {
            if let Some(id) = f.metadata.kind.as_func_def_id() {
                out.push(Ok((id.qname.module().clone(), id.qname.range())));
            }
        };
        match ty {
            Type::Function(f) => function(f, out),
            Type::BoundMethod(method) => match &method.func {
                BoundMethodType::Function(f) => function(f, out),
                BoundMethodType::Forall(forall) => function(&forall.body, out),
                BoundMethodType::Overload(o) => self.callee_defs(handle, &Type::Overload(o.clone()), keyword, out),
            },
            Type::Overload(o) => {
                for signature in o.signatures.iter() {
                    match signature {
                        OverloadType::Function(f) => function(f, out),
                        OverloadType::Forall(forall) => function(&forall.body, out),
                    }
                }
            }
            Type::Union(union) => {
                for member in union.members.clone() {
                    self.callee_defs(handle, &member, keyword, out);
                }
            }
            Type::ClassDef(class) => self.member_defs(handle, class, "__init__", Some(keyword), out),
            Type::ClassType(instance) => {
                let class = instance.class_object().clone();
                self.member_defs(handle, &class, "__call__", None, out);
            }
            _ => {}
        }
    }

    /// The first `def` of `member` along `class`'s MRO; without one, the first field named `field`.
    fn member_defs(&mut self, handle: &Handle, class: &Class, member: &str, field: Option<&str>,
                   out: &mut Vec<Result<(Module, TextRange), (Module, TextRange)>>) {
        let classes = self.mro(handle, class);
        let member_name = ruff_python_ast::name::Name::new(member);
        for ancestor in &classes {
            let Some(fields) = self.transaction.get_class_fields(handle, ancestor) else { continue };
            let Some(range) = fields.field_decl_range(&member_name) else { continue };
            let module = ancestor.module(&self.transaction.type_env(handle)).clone();
            if self.def_at(&module, range).is_some() {
                out.push(Ok((module, range)));
                return;
            }
        }
        let Some(field) = field else { return };
        let field_name = ruff_python_ast::name::Name::new(field);
        for ancestor in &classes {
            let Some(fields) = self.transaction.get_class_fields(handle, ancestor) else { continue };
            if let Some(range) = fields.field_decl_range(&field_name) {
                out.push(Err((ancestor.module(&self.transaction.type_env(handle)).clone(), range)));
                return;
            }
        }
    }

    /// The first field named `name` along `class`'s MRO, by its declaration.
    fn field_declaration(&mut self, handle: &Handle, class: &Class, name: &str) -> Option<(Module, TextRange)> {
        let field_name = ruff_python_ast::name::Name::new(name);
        let classes = self.mro(handle, class);
        let env = self.transaction.type_env(handle);
        for ancestor in classes {
            let fields = self.transaction.get_class_fields(handle, &ancestor)?;
            if let Some(range) = fields.field_decl_range(&field_name) {
                return Some((ancestor.module(&env).clone(), range));
            }
        }
        None
    }

    /// Whether `range` is the name an import statement binds (`from m import x`, `import a as b`).
    fn is_import_alias(&mut self, module: &Module, range: TextRange) -> bool {
        let Some(path) = path_of(module) else { return false };
        let handle = self.handle(Path::new(&path));
        let Some(ast) = self.ast(&handle) else { return false };
        let root = AnyNodeRef::from(&*ast);
        if range.is_empty() || !root.range().contains_range(range) {
            return false;
        }
        let ancestors: Vec<AnyNodeRef> = covering_node(root, range).ancestors().collect();
        matches!((ancestors.first(), ancestors.get(1)),
            (Some(AnyNodeRef::Identifier(id)), Some(AnyNodeRef::Alias(_))) if id.range == range)
    }

    /// The `def` whose name spans `name_range` in `module`.
    fn def_at(&mut self, module: &Module, name_range: TextRange) -> Option<ast::StmtFunctionDef> {
        let path = path_of(module)?;
        let handle = self.handle(Path::new(&path));
        let ast = self.ast(&handle)?;
        let covering = covering_node(AnyNodeRef::from(&*ast), name_range);
        covering.ancestors().find_map(|n| match n {
            AnyNodeRef::StmtFunctionDef(f) if f.name.range == name_range => Some(f.clone()),
            _ => None,
        })
    }

    /// The declarations of a call's keyword `name`, from the callee's types: the parameter it binds in each `def`
    /// called (the `def` itself when only its `**kwargs` takes it), or the dataclass field it fills.
    fn keyword_declarations(&mut self, handle: &Handle, callee: TextRange, name: &str) -> Vec<(Module, TextRange)> {
        let Some(ty) = self.expr_type(handle, callee) else { return vec![] };
        let mut defs = Vec::new();
        self.callee_defs(handle, &ty, name, &mut defs);
        let mut out = Vec::new();
        for found in defs {
            match found {
                Err(field) => out.push(field),
                Ok((module, range)) => {
                    let Some(def) = self.def_at(&module, range) else { continue };
                    let parameters = &def.parameters;
                    let named = parameters.iter_non_variadic_params().find(|p| p.parameter.name.as_str() == name);
                    // A constructor taking `**data` (pydantic's) fills the class's field of that name.
                    let field = match (&named, &ty) {
                        (None, Type::ClassDef(class)) => self.field_declaration(handle, class, name),
                        _ => None,
                    };
                    match (named, field, &parameters.kwarg) {
                        (Some(p), _, _) => out.push((module, p.parameter.name.range)),
                        (None, Some(field), _) => out.push(field),
                        (None, None, Some(_)) => out.push((module, def.name.range)),
                        _ => {}
                    }
                }
            }
        }
        out.dedup();
        out
    }

    /// The type definitions at `offset`: the classes of the value's type, unions expanded (Pyrefly's own answer also
    /// lists every class inside the type, its arguments and fields, which basedpyright's does not).
    fn type_definition(&self, handle: &Handle, offset: TextSize) -> Vec<Value> {
        let Ok(found) = self.transaction.goto_type_definition(handle, offset) else { return vec![] };
        let env = self.transaction.type_env(handle);
        let mut top: Vec<(String, TextRange)> = Vec::new();
        if let Some(ty) = self.transaction.get_type_at(handle, offset) {
            let members: Vec<Type> = match ty {
                Type::Union(union) => union.members.clone(),
                other => vec![other],
            };
            for member in members {
                let class = match &member {
                    Type::ClassType(ct) => Some(ct.class_object().clone()),
                    Type::ClassDef(class) => Some(class.clone()),
                    _ => None,
                };
                if let Some(class) = class
                    && let Some(path) = path_of(class.module(&env))
                {
                    top.push((path, class.range(&env)));
                }
            }
        }
        let all: Vec<_> = found.iter().filter_map(|t| Some((path_of(&t.module)?, t.range, t))).collect();
        let kept: Vec<_> = all.iter().filter(|(path, range, _)| top.iter().any(|(p, r)| p == path && r == range)).collect();
        let chosen: Vec<_> = if kept.is_empty() { all.iter().take(1).collect() } else { kept };
        chosen.into_iter().filter_map(|(_, _, t)| location(&t.module, t.range)).collect()
    }

    fn expr_type(&self, handle: &Handle, range: TextRange) -> Option<Type> {
        self.transaction.get_answers(handle)?.get_type_trace(range)
    }

    fn verdict(&mut self, handle: &Handle, offset: TextSize) -> Option<&'static str> {
        let ast = self.ast(handle)?;
        let (site, _) = site_at(&ast, offset)?;
        if !matches!(site, Site::Name | Site::Member(_) | Site::Parameter(_)) {
            return None;
        }
        let ty = match self.transaction.get_type_at_preserving_declaration(handle, offset) {
            Some(ty) => ty,
            // A lambda's parameter has no declaration to preserve; its use is traced.
            None => self.name_type(&ast, handle, offset)?,
        };
        type_verdict(&ty)
    }

    /// The traced type of the name expression starting at `offset`.
    fn name_type(&self, ast: &ModModule, handle: &Handle, offset: TextSize) -> Option<Type> {
        let covering = covering_node(AnyNodeRef::from(ast), TextRange::at(offset, TextSize::new(1)));
        match covering.node() {
            AnyNodeRef::ExprName(name) => self.expr_type(handle, name.range),
            _ => None,
        }
    }

    fn access(&mut self, handle: &Handle, attr: &ast::ExprAttribute) -> Option<&'static str> {
        let receiver = &*attr.value;
        if matches!(receiver, Expr::Name(_) | Expr::Attribute(_)) {
            let at = match receiver {
                Expr::Attribute(inner) => inner.attr.start(),
                other => other.start(),
            };
            return self.verdict(handle, at);
        }
        let Some(kind) = self.verdict(handle, attr.attr.start()) else {
            let receiver_verdict = self.expr_type(handle, receiver.range()).and_then(|t| type_verdict(&t));
            return (receiver_verdict == Some("Never")).then_some("Never");
        };
        let declared = self
            .definition_items(handle, attr.attr.start())
            .into_iter()
            .any(|(module, range)| {
                let Some(path) = path_of(&module) else { return false };
                let target = self.handle(Path::new(&path));
                self.verdict(&target, range.start()).is_some()
            });
        if declared { None } else { Some(kind) }
    }

    /// The module-level `from M import X [as Y]` aliases of `ast` binding `name`.
    fn import_aliases<'m>(ast: &'m ModModule, name: &str) -> Vec<(&'m ast::StmtImportFrom, &'m ast::Alias)> {
        let mut out = Vec::new();
        for stmt in &ast.body {
            if let Stmt::ImportFrom(import) = stmt {
                for alias in &import.names {
                    if alias.asname.as_ref().unwrap_or(&alias.name).as_str() == name {
                        out.push((import, alias));
                    }
                }
            }
        }
        out
    }

    /// The `from M import X [as Y]` bindings passed through from `name` in `path`'s module scope, in order, each as
    /// the name it binds; `only` keeps the first hop to the alias starting there.
    fn bindings(&mut self, path: &Path, name: &str, only: Option<TextSize>) -> Vec<Value> {
        let mut out = Vec::new();
        let mut seen = HashSet::new();
        let mut frontier = VecDeque::from([(path.to_owned(), name.to_owned(), only)]);
        while let Some((path, name, only)) = frontier.pop_front() {
            let handle = self.handle(&path);
            let Some(ast) = self.ast(&handle) else { continue };
            let Some(module) = self.module(&handle) else { continue };
            for (import, alias) in Self::import_aliases(&ast, &name) {
                let bound = alias.asname.as_ref().unwrap_or(&alias.name).range;
                if only.is_some_and(|start| start != bound.start()) || !seen.insert((path.clone(), bound)) {
                    continue;
                }
                out.extend(location(&module, bound));
                let Some(from) = import.module.as_ref() else { continue };
                let last = from.as_str().rfind('.').map_or(0, |i| i + 1);
                let at = from.start() + TextSize::try_from(last).unwrap_or_default();
                let Some((target, _)) = self.definition_items(&handle, at).into_iter().next() else { continue };
                let Some(target_path) = path_of(&target) else { continue };
                frontier.push_back((PathBuf::from(target_path), alias.name.to_string(), None));
            }
        }
        out
    }

    fn occurrence(&mut self, handle: &Handle, module: &Module, path: &str, start: TextSize, name: &str, kind: &str,
                  bindings: Vec<Value>, receiver: Option<&str>) -> Value {
        let range = TextRange::at(start, TextSize::of(name));
        json!({
            "path": path, "range": range_of(module, range), "name": name, "kind": kind,
            "declarations": self.definition(handle, start), "bindings": bindings, "receiver": receiver,
        })
    }

    fn occurrences(&mut self, path: &str, names: &HashSet<String>, out: &mut Vec<Value>) {
        let file = PathBuf::from(path);
        let handle = self.handle(&file);
        let (Some(ast), Some(module)) = (self.ast(&handle), self.module(&handle)) else { return };
        let mut collect = Collect { names, starts: Vec::new(), strings: Vec::new() };
        collect.visit_body(&ast.body);
        let mut starts = collect.starts;
        starts.sort();
        starts.dedup();
        for (start, name) in starts {
            let Some((site, _)) = site_at(&ast, start) else { continue };
            let (kind, receiver, bindings) = match site {
                Site::Name => ("name", None, self.bindings(&file, &name, None)),
                Site::Member(attr) => ("member", self.access(&handle, attr), vec![]),
                Site::Keyword(_) => ("keyword", None, vec![]),
                Site::Import => ("import", None, self.bindings(&file, &name, Some(start))),
                Site::Alias => ("alias", None, self.bindings(&file, &name, Some(start))),
                Site::Module => ("module", None, vec![]),
                _ => ("name", None, vec![]),
            };
            let found = self.occurrence(&handle, &module, path, start, &name, kind, bindings, receiver);
            out.push(found);
        }
        for string in collect.strings {
            for (start, name) in forward_names(string, names) {
                let bindings = self.bindings(&file, &name, None);
                let found = self.occurrence(&handle, &module, path, start, &name, "forward-reference", bindings, None);
                out.push(found);
            }
        }
        for entry in dunder_all_entries(&ast, names) {
            let range = TextRange::new(entry.start() + entry.flags.opener_len(), entry.end() - entry.flags.closer_len());
            let name = entry.value.to_string();
            let declarations = self.definition(&handle, range.start());
            let bindings = self.bindings(&file, &name, None);
            out.push(json!({
                "path": path, "range": range_of(&module, range), "name": name, "kind": "all-entry",
                "declarations": declarations, "bindings": bindings, "receiver": null,
            }));
        }
    }

    fn signature(&mut self, handle: &Handle, offset: TextSize) -> Value {
        let empty = json!({"alternatives": [], "callee": null});
        let Some(ast) = self.ast(handle) else { return empty };
        let call = match site_at(&ast, offset) {
            Some((Site::Keyword(call), _)) => call,
            Some((_, call)) => call,
            None => None,
        };
        let Some(call) = call else { return empty };
        let answers = self.transaction.get_answers(handle);
        let traced = answers.as_ref().and_then(|a| a.get_all_overload_trace(call.arguments.range()));
        let mut found = Vec::new();
        match traced {
            Some((callables, _)) => {
                for callable in callables {
                    // A traced constructor is its unbound `__init__` or `__new__`.
                    let unbound = match &callable.params {
                        Params::List(list) => matches!(list.items().first(),
                            Some(Param::Pos(name, ..) | Param::PosOnly(Some(name), ..)) if matches!(name.as_str(), "self" | "cls")),
                        _ => false,
                    };
                    found.push(keyword_names(&callable.params, unbound));
                }
            }
            None => match self.expr_type(handle, call.func.range()) {
                Some(ty) => alternatives(&ty, false, &mut found),
                None => found.push(vec![]),
            },
        }
        let callee = self.expr_type(handle, call.func.range()).and_then(|t| type_verdict(&t));
        json!({"alternatives": found, "callee": callee})
    }

    fn is_user_path(&self, path: &Path) -> bool {
        path.starts_with(self.workspace)
            && !path.components().any(|c| {
                c.as_os_str().to_str().is_some_and(|c| {
                    matches!(c, ".venv" | "site-packages") || c.starts_with("pyrefly_bundled_typeshed")
                })
            })
    }

    fn class_facts(&mut self, handle: &Handle, offset: TextSize) -> Value {
        let empty = json!({"mro": [], "members": []});
        let Some(ast) = self.ast(handle) else { return empty };
        let Some((Site::Class(_), _)) = site_at(&ast, offset) else { return empty };
        let Some(Type::ClassDef(class)) = self.transaction.get_type_at_preserving_declaration(handle, offset) else {
            return empty;
        };
        let Some(class_path) = path_of(class.module(&self.transaction.type_env(handle))) else { return empty };
        let class_handle = self.handle(Path::new(&class_path));
        let env = self.transaction.type_env(handle);
        let Some(solutions) = self.transaction.get_solutions(&class_handle) else { return empty };
        let Some(mro) = solutions.get_hashed_opt(Hashed::new(&KeyClassMro(class.index()))) else { return empty };
        let stdlib = self.transaction.get_stdlib(handle);
        let mut out = Vec::new();
        let mut members: Vec<String> = Vec::new();
        for ancestor in mro.ancestors(&stdlib) {
            let object = ancestor.class_object();
            let module = object.module(&env);
            out.extend(location(module, object.range(&env)));
            let Some(path) = path_of(module) else { continue };
            if self.is_user_path(Path::new(&path)) {
                continue;
            }
            if let Some(fields) = self.transaction.get_class_fields(handle, object) {
                for name in &self.members {
                    if fields.contains(&ruff_python_ast::name::Name::new(name)) && !members.contains(name) {
                        members.push(name.clone());
                    }
                }
            }
        }
        json!({"mro": out, "members": members})
    }

    fn answer(&mut self, handle: &Handle, path: &str, position: &Value, kinds: &[String]) -> Value {
        let offset = offset_of(self.transaction, handle, position).unwrap_or_default();
        let mut answer = json!({"path": path, "position": position});
        let mut reached = Vec::new();
        for kind in kinds {
            let value = match kind.as_str() {
                "definition" => {
                    let found = self.definition(handle, offset);
                    reached.extend(found.clone());
                    Value::Array(found)
                }
                "typeDefinition" => {
                    let found = self.type_definition(handle, offset);
                    reached.extend(found.clone());
                    Value::Array(found)
                }
                "verdict" => json!(self.verdict(handle, offset)),
                "class" => self.class_facts(handle, offset),
                "signature" => self.signature(handle, offset),
                "access" => {
                    let ast = self.ast(handle);
                    match ast.as_deref().and_then(|a| site_at(a, offset)) {
                        Some((Site::Member(attr), _)) => {
                            let attr = attr.clone();
                            json!(self.access(handle, &attr))
                        }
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

    fn fact(&mut self, path: &Path, offset: TextSize) {
        if !self.fact_at.insert((path.to_owned(), offset)) {
            return;
        }
        let handle = self.handle(path);
        let Some(module) = self.module(&handle) else { return };
        let position = position_of(&module, offset);
        let answer = self.answer(&handle, &path.to_string_lossy(), &position, &["definition".to_owned()]);
        self.followed.push(answer);
    }

    fn follow(&mut self, location: &Value) {
        let Some(path) = location.get("path").and_then(Value::as_str) else { return };
        let path = PathBuf::from(path);
        let handle = self.handle(&path);
        let Some(start) = location.get("range").and_then(|r| r.get("start")) else { return };
        let Ok(offset) = offset_of(self.transaction, &handle, start) else { return };
        if !self.followed_at.insert((path.clone(), offset)) || !self.is_user_path(&path) {
            return;
        }
        let Some(ast) = self.ast(&handle) else { return };
        let mut names: Vec<TextSize> = Vec::new();
        match site_at(&ast, offset) {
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
            Some((Site::Function(function), _)) | Some((Site::Parameter(Some(function)), _)) => {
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
            self.fact(&path, name);
        }
    }

    pub fn run(mut self, params: &Value) -> Result<Value, String> {
        let strings = |key: &str| -> Vec<String> {
            params
                .get(key)
                .and_then(Value::as_array)
                .map(|a| a.iter().filter_map(Value::as_str).map(str::to_owned).collect())
                .unwrap_or_default()
        };
        let names: HashSet<String> = strings("names").into_iter().collect();
        self.members = strings("members");
        let mut occurrences = Vec::new();
        if !names.is_empty() {
            for path in strings("files") {
                self.occurrences(&path, &names, &mut occurrences);
            }
        }
        let mut answers = Vec::new();
        for fact in params.get("facts").and_then(Value::as_array).into_iter().flatten() {
            let path = fact.get("path").and_then(Value::as_str).ok_or("fact without a path")?;
            let handle = self.handle(Path::new(path));
            let position = fact.get("position").ok_or("fact without a position")?;
            let kinds: Vec<String> = fact
                .get("kinds")
                .and_then(Value::as_array)
                .map(|a| a.iter().filter_map(Value::as_str).map(str::to_owned).collect())
                .unwrap_or_default();
            answers.push(self.answer(&handle, path, position, &kinds));
        }
        Ok(json!({"occurrences": occurrences, "answers": answers, "followed": self.followed}))
    }
}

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

/// The keyword name of `call`'s argument starting at `offset`.
fn keyword_at(call: &ast::ExprCall, offset: TextSize) -> Option<String> {
    call.arguments
        .keywords
        .iter()
        .find_map(|k| k.arg.as_ref().filter(|a| a.start() == offset).map(|a| a.to_string()))
}
