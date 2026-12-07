//! The ty core: answers the sidecar protocol from a linked ty, as `pyright_export.cjs` answers it from basedpyright.

mod config;
mod export;
mod system;

use std::sync::Arc;

use checker_spike_contract::{Core, Info};
use ruff_db::diagnostic::Severity;
use ruff_db::files::{File, FilePath, system_path_to_file};
use ruff_db::source::{line_index, source_text};
use ruff_db::system::{OsSystem, SystemPath, SystemPathBuf};
use ruff_source_file::{OneIndexed, PositionEncoding, SourceLocation};
use ruff_text_size::{TextRange, TextSize};
use serde_json::{Value, json};
use ty_project::metadata::ProjectMetadata;
use ty_project::metadata::options::Options;
use ruff_ranged_value::ValueSource;
use ty_project::watch::{ChangeEvent, CreatedKind, DeletedKind};
use ty_project::{CheckMode, ProjectDatabase};

use crate::system::{Overlay, OverlaySystem};

pub const CHECKER: &str = "ty";
pub const VERSION: &str = "1.2.0";
pub const REVISION: &str = env!("CHECKER_REVISION");

pub struct TyCore {
    pub workspace: SystemPathBuf,
    db: ProjectDatabase,
    overlay: Arc<Overlay>,
}

fn param<'a>(params: &'a Value, key: &str) -> Result<&'a Value, String> {
    params.get(key).ok_or_else(|| format!("missing parameter `{key}`"))
}

fn param_str<'a>(params: &'a Value, key: &str) -> Result<&'a str, String> {
    param(params, key)?.as_str().ok_or_else(|| format!("parameter `{key}` is not a string"))
}

impl TyCore {
    fn file(&self, path: &str) -> Result<File, String> {
        system_path_to_file(&self.db, SystemPath::new(path)).map_err(|e| format!("{path}: {e}"))
    }

    fn set_text(&mut self, params: &Value) -> Result<Value, String> {
        let path = SystemPathBuf::from(param_str(params, "path")?);
        self.overlay.set(path.clone(), param_str(params, "text")?);
        File::sync_path(&mut self.db, &path);
        Ok(Value::Null)
    }

    /// Tells the database which files changed on disk since it last read them (no watcher runs).
    fn sync(&mut self, params: &Value) -> Result<Value, String> {
        let paths = |key: &str| -> Vec<SystemPathBuf> {
            params.get(key).and_then(Value::as_array).into_iter().flatten()
                .filter_map(Value::as_str).map(SystemPathBuf::from).collect()
        };
        let mut events: Vec<ChangeEvent> = paths("changed").into_iter().map(ChangeEvent::file_content_changed).collect();
        events.extend(paths("created").into_iter().map(|path| ChangeEvent::Created { path, kind: CreatedKind::File }));
        events.extend(paths("deleted").into_iter().map(|path| ChangeEvent::Deleted { path, kind: DeletedKind::File }));
        if params.get("rescan").and_then(Value::as_bool).unwrap_or(false) {
            events.push(ChangeEvent::Rescan);
        }
        let result = self.db.apply_changes(&events);
        Ok(json!({"events": events.len(), "project_changed": result.project_changed()}))
    }

    fn definition(&self, params: &Value) -> Result<Value, String> {
        let file = self.file(param_str(params, "path")?)?;
        let offset = offset_of(&self.db, file, param(params, "position")?)?;
        Ok(Value::Array(export::Exporter::new(&self.db, &self.workspace).definition(file, offset)))
    }

    fn diagnostics(&self, params: &Value) -> Result<Value, String> {
        let file = self.file(param_str(params, "path")?)?;
        let mut out = Vec::new();
        for diagnostic in self.db.check_file(file) {
            let Some(span) = diagnostic.primary_span() else { continue };
            if span.expect_ty_file() != file {
                continue;
            }
            let Some(range) = span.range() else { continue };
            // trmv's Literal probe calls `reveal_type` unimported, which basedpyright accepts.
            if diagnostic.id().as_str() == "undefined-reveal" {
                continue;
            }
            let severity = match diagnostic.severity() {
                Severity::Hint => 4,
                Severity::Info => 3,
                Severity::Warning => 2,
                Severity::Error | Severity::Fatal => 1,
            };
            out.push(json!({
                "range": range_of(&self.db, file, range),
                "code": diagnostic.id().as_str(),
                "severity": severity,
                "message": diagnostic.concise_message().to_string(),
            }));
        }
        Ok(Value::Array(out))
    }

    fn export(&self, params: &Value) -> Result<Value, String> {
        export::Exporter::new(&self.db, &self.workspace).run(params)
    }
}

impl Core for TyCore {
    fn initialize(workspace: &str) -> Result<(Self, Info), String> {
        let root = SystemPathBuf::from(workspace);
        let overlay = Arc::new(Overlay::default());
        let system = OverlaySystem::new(OsSystem::new(&root), overlay.clone());
        let mut metadata = ProjectMetadata::discover(&root, &system).map_err(|e| e.to_string())?;
        metadata.apply_configuration_files(&system).map_err(|e| e.to_string())?;
        if let Some(options) = config::environment_toml(std::path::Path::new(workspace)) {
            let options = Options::from_toml_str(&options, ValueSource::Cli).map_err(|e| e.to_string())?;
            metadata.set_override_options(options);
        }
        let mut db = ProjectDatabase::fallible(metadata, system).map_err(|e| e.to_string())?;
        db.set_check_mode(CheckMode::AllFiles);
        let info = Info { checker: CHECKER.to_owned(), version: VERSION.to_owned(), revision: REVISION.to_owned() };
        Ok((TyCore { workspace: root, db, overlay }, info))
    }

    fn call(&mut self, method: &str, params: Value) -> Result<Value, String> {
        match method {
            "open" | "change" => self.set_text(&params),
            "sync" => self.sync(&params),
            "definition" => self.definition(&params),
            "diagnostics" => self.diagnostics(&params),
            "export" => self.export(&params),
            _ => Err(format!("unknown method: {method}")),
        }
    }
}

/// The character offset of an LSP position (0-based line, UTF-16 character) in `file`'s current text.
pub(crate) fn offset_of(db: &ProjectDatabase, file: File, position: &Value) -> Result<TextSize, String> {
    let line = position.get("line").and_then(Value::as_u64).ok_or("position without a line")?;
    let character = position.get("character").and_then(Value::as_u64).ok_or("position without a character")?;
    let text = source_text(db, file);
    let index = line_index(db, file);
    let location = SourceLocation {
        line: OneIndexed::from_zero_indexed(line as usize),
        character_offset: OneIndexed::from_zero_indexed(character as usize),
    };
    Ok(index.offset(location, text.as_str(), PositionEncoding::Utf16))
}

pub(crate) fn position_of(db: &ProjectDatabase, file: File, offset: TextSize) -> Value {
    let text = source_text(db, file);
    let location = line_index(db, file).source_location(offset, text.as_str(), PositionEncoding::Utf16);
    json!({"line": location.line.to_zero_indexed(), "character": location.character_offset.to_zero_indexed()})
}

pub(crate) fn range_of(db: &ProjectDatabase, file: File, range: TextRange) -> Value {
    json!({"start": position_of(db, file, range.start()), "end": position_of(db, file, range.end())})
}

/// A file's path as a real file: vendored typeshed files are written to ty's cache first.
pub(crate) fn path_of(db: &ProjectDatabase, file: File) -> Option<String> {
    match file.path(db) {
        FilePath::System(path) => Some(path.to_string()),
        FilePath::Vendored(path) => ty_ide::cached_vendored_path(db, path).map(|p| p.to_string()),
        FilePath::SystemVirtual(_) => None,
    }
}

pub(crate) fn location(db: &ProjectDatabase, file: File, range: TextRange) -> Option<Value> {
    Some(json!({"path": path_of(db, file)?, "range": range_of(db, file, range)}))
}
