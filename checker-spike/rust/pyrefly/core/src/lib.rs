//! The Pyrefly core: answers the sidecar protocol from a linked Pyrefly, as `pyright_export.cjs` answers it from
//! basedpyright.

mod export;

use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;

use checker_spike_contract::{Core, Info};
use clap::Parser as _;
use pyrefly::commands::config_finder::default_config_finder_with_overrides;
use pyrefly_config::args::ConfigOverrideArgs;
use pyrefly::lsp::module_helpers::to_real_path;
use pyrefly::state::load::FileContents;
use pyrefly::state::require::Require;
use pyrefly::state::state::{State, Transaction};
use pyrefly_build::handle::Handle;
use pyrefly_config::error_kind::Severity;
use pyrefly_python::module::Module;
use pyrefly_python::module_name::{ModuleName, ModuleNameWithKind};
use pyrefly_python::module_path::ModulePath;
use pyrefly_util::thread_pool::ThreadCount;
use ruff_text_size::{Ranged, TextRange, TextSize};
use serde_json::{Value, json};

pub const CHECKER: &str = "pyrefly";
pub const VERSION: &str = "1.5.2";
pub const REVISION: &str = env!("CHECKER_REVISION");

pub struct PyreflyCore {
    pub workspace: PathBuf,
    state: State,
    handles: HashMap<PathBuf, Handle>,
}

fn param<'a>(params: &'a Value, key: &str) -> Result<&'a Value, String> {
    params.get(key).ok_or_else(|| format!("missing parameter `{key}`"))
}

fn param_str<'a>(params: &'a Value, key: &str) -> Result<&'a str, String> {
    param(params, key)?.as_str().ok_or_else(|| format!("parameter `{key}` is not a string"))
}

/// The handle of a file on disk (an opened text stands for it, through the spike's patch).
pub(crate) fn handle_for(state: &State, path: &Path) -> Handle {
    let module_path = ModulePath::filesystem(path.to_owned());
    state
        .config_finder()
        .python_file(ModuleNameWithKind::guaranteed(ModuleName::unknown()), &module_path)
        .handle_from_module_path(module_path)
}

impl PyreflyCore {
    fn handle(&mut self, path: &str) -> Handle {
        let path = PathBuf::from(path);
        if let Some(handle) = self.handles.get(&path) {
            return handle.clone();
        }
        let handle = handle_for(&self.state, &path);
        self.handles.insert(path, handle.clone());
        handle
    }

    /// Runs `handles` to `Require::Everything` and commits, so queries on later transactions see them in full.
    fn run(&self, handles: &[Handle], memory: Vec<(PathBuf, Option<Arc<FileContents>>)>) {
        let mut transaction = self.state.new_committable_transaction(Require::Exports, None);
        if !memory.is_empty() {
            transaction.as_mut().set_memory(memory);
        }
        transaction.as_mut().run(handles, Require::Everything, None);
        self.state.commit_transaction(transaction, None);
    }

    fn set_text(&mut self, params: &Value) -> Result<Value, String> {
        let path = param_str(params, "path")?.to_owned();
        let text = param_str(params, "text")?.to_owned();
        let handle = self.handle(&path);
        self.run(&[handle], vec![(PathBuf::from(path), Some(Arc::new(FileContents::from_source(text))))]);
        Ok(Value::Null)
    }

    fn definition(&mut self, params: &Value) -> Result<Value, String> {
        let handle = self.handle(param_str(params, "path")?);
        self.run(std::slice::from_ref(&handle), vec![]);
        let mut transaction = self.state.transaction();
        let offset = offset_of(&transaction, &handle, param(params, "position")?)?;
        let found = export::Exporter::new(&mut transaction, &self.workspace).definition(&handle, offset);
        Ok(Value::Array(found))
    }

    fn diagnostics(&mut self, params: &Value) -> Result<Value, String> {
        let handle = self.handle(param_str(params, "path")?);
        self.run(std::slice::from_ref(&handle), vec![]);
        let transaction = self.state.transaction();
        let module = transaction.get_module_info(&handle).ok_or("no module")?;
        let mut out = Vec::new();
        let collected = transaction.get_errors([&handle]).collect_errors();
        for error in collected.ordinary.iter().chain(&collected.hints).chain(&collected.directives) {
            // trmv's Literal probe calls `reveal_type` unimported, which basedpyright accepts.
            if error.path() != module.path() || error.error_kind().to_name() == "unimported-directive" {
                continue;
            }
            let severity = match error.severity() {
                Severity::Error => 1,
                Severity::Warn => 2,
                Severity::Info => 3,
                Severity::Hint | Severity::Ignore => 4,
            };
            // A revealed type spans its call's parenthesised argument; basedpyright's spans the operand.
            let mut range = error.range();
            let contents = module.contents();
            if error.error_kind().to_name() == "reveal-type"
                && contents.get(range.start().to_usize()..range.start().to_usize() + 1) == Some("(")
                && contents.get(range.end().to_usize() - 1..range.end().to_usize()) == Some(")")
            {
                range = TextRange::new(range.start() + TextSize::new(1), range.end() - TextSize::new(1));
            }
            out.push(json!({
                "range": range_of(&module, range),
                "code": error.error_kind().to_name(),
                "severity": severity,
                "message": error.msg().to_string(),
            }));
        }
        Ok(Value::Array(out))
    }

    fn export(&mut self, params: &Value) -> Result<Value, String> {
        let mut paths: Vec<String> = Vec::new();
        for file in params.get("files").and_then(Value::as_array).into_iter().flatten().filter_map(Value::as_str) {
            paths.push(file.to_owned());
        }
        for fact in params.get("facts").and_then(Value::as_array).into_iter().flatten() {
            paths.extend(fact.get("path").and_then(Value::as_str).map(str::to_owned));
        }
        let handles: Vec<Handle> = paths.iter().map(|p| self.handle(p)).collect();
        if !handles.is_empty() {
            self.run(&handles, vec![]);
        }
        let mut transaction = self.state.transaction();
        export::Exporter::new(&mut transaction, &self.workspace).run(params)
    }
}

impl Core for PyreflyCore {
    fn initialize(workspace: &str) -> Result<(Self, Info), String> {
        // Without a Pyrefly config of its own, Pyrefly checks with its lenient `basic` preset (no Literal mismatch,
        // no missing attribute); a migrated basedpyright section and the gate both check fully: preset `default`.
        // Unconfigured, Pyrefly guesses its import roots and misses relative imports across a package; basedpyright
        // resolves imports from the project root.
        let mut args = vec!["pyrefly".to_owned(), "--preset".to_owned(), "default".to_owned(), "--search-path".to_owned(),
                            workspace.to_owned()];
        // basedpyright's environment: its `venvPath`/`venv`, else the project's `.venv` (Pyrefly would take the
        // interpreter on PATH, the tool's own).
        match project_environment(Path::new(workspace)) {
            Some(Environment::Interpreter(python)) => {
                args.extend(["--python-interpreter-path".to_owned(), python.to_string_lossy().into_owned()]);
            }
            Some(Environment::SitePackages(paths)) => {
                args.push("--skip-interpreter-query".to_owned());
                for path in paths {
                    args.extend(["--site-packages-path".to_owned(), path.to_string_lossy().into_owned()]);
                }
            }
            None => {}
        }
        let overrides = ConfigOverrideArgs::try_parse_from(args).map_err(|e| e.to_string())?;
        let state = State::new(default_config_finder_with_overrides(overrides, false, None), ThreadCount::default());
        let info = Info { checker: CHECKER.to_owned(), version: VERSION.to_owned(), revision: REVISION.to_owned() };
        Ok((PyreflyCore { workspace: PathBuf::from(workspace), state, handles: HashMap::new() }, info))
    }

    fn call(&mut self, method: &str, params: Value) -> Result<Value, String> {
        match method {
            "open" | "change" => self.set_text(&params),
            "definition" => self.definition(&params),
            "diagnostics" => self.diagnostics(&params),
            "export" => self.export(&params),
            _ => Err(format!("unknown method: {method}")),
        }
    }
}

pub(crate) fn offset_of(transaction: &Transaction, handle: &Handle, position: &Value) -> Result<TextSize, String> {
    let line = position.get("line").and_then(Value::as_u64).ok_or("position without a line")?;
    let character = position.get("character").and_then(Value::as_u64).ok_or("position without a character")?;
    let module = transaction.get_module_info(handle).ok_or("no module")?;
    Ok(module.from_lsp_position(lsp_types::Position { line: line as u32, character: character as u32 }, None))
}

pub(crate) fn position_of(module: &Module, offset: TextSize) -> Value {
    let position = module.to_lsp_position(offset);
    json!({"line": position.line, "character": position.character})
}

pub(crate) fn range_of(module: &Module, range: TextRange) -> Value {
    json!({"start": position_of(module, range.start()), "end": position_of(module, range.end())})
}

pub(crate) fn path_of(module: &Module) -> Option<String> {
    to_real_path(module.path()).map(|p| p.to_string_lossy().into_owned())
}

pub(crate) fn location(module: &Module, range: TextRange) -> Option<Value> {
    Some(json!({"path": path_of(module)?, "range": range_of(module, range)}))
}

enum Environment {
    Interpreter(PathBuf),
    SitePackages(Vec<PathBuf>),
}

/// basedpyright's configured venv (`venvPath`/`venv` in `pyrightconfig.json` or `[tool.basedpyright]` /
/// `[tool.pyright]`), else the project's `.venv`: its interpreter, or without one its `site-packages`.
fn project_environment(root: &Path) -> Option<Environment> {
    let settings: Option<toml::Value> = std::fs::read_to_string(root.join("pyrightconfig.json"))
        .ok()
        .and_then(|t| serde_json::from_str::<serde_json::Value>(&t).ok())
        .and_then(|v| toml::Value::try_from(v).ok())
        .or_else(|| {
            let pyproject: toml::Table = std::fs::read_to_string(root.join("pyproject.toml")).ok()?.parse().ok()?;
            let tool = pyproject.get("tool")?.as_table()?;
            tool.get("basedpyright").or_else(|| tool.get("pyright")).cloned()
        });
    let text = |key: &str| settings.as_ref()?.get(key)?.as_str().map(str::to_owned);
    let venv = match text("venv") {
        Some(venv) => text("venvPath").map_or_else(|| root.to_path_buf(), |p| root.join(p)).join(venv),
        None => root.join(".venv"),
    };
    let python = venv.join("bin").join("python");
    if python.is_file() {
        return Some(Environment::Interpreter(python));
    }
    let site: Vec<PathBuf> = std::fs::read_dir(venv.join("lib"))
        .ok()?
        .flatten()
        .map(|e| e.path().join("site-packages"))
        .filter(|p| p.is_dir())
        .collect();
    (!site.is_empty()).then_some(Environment::SitePackages(site))
}
