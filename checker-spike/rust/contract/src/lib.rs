//! The sidecar protocol every core answers, and the loop serving it.
//!
//! One JSON request per stdin line, `{"id", "method", "params"}`; one answer per stdout line, `{"id", "result",
//! "core_seconds"}` (the time the core spent answering) or `{"id", "error": {"message"}}`. Paths are absolute file paths; positions are LSP positions (0-based line, UTF-16
//! character). Methods and their shapes are the ones `trmv.lang.LanguageServer` exchanges with basedpyright's
//! `la.exportOccurrences`:
//!
//! - `initialize {workspace}` -> `{checker, version, revision}`
//! - `open {path, text, version}`, `change {path, text, version}` -> `null`
//! - `definition {path, position}` -> `[{path, range}]`
//! - `diagnostics {path}` -> `[{range, code, severity, message}]`
//! - `export {names, files, facts: [{path, position, kinds}], members}` -> `{occurrences, answers, followed}`, each
//!   occurrence `{path, range, name, kind, declarations, bindings, receiver}`, each fact `{path, position}` plus one key
//!   per kind asked (`definition`, `typeDefinition`, `verdict`, `access`, `class: {mro, members}`,
//!   `signature: {alternatives, callee}`)
//! - `sync {changed, created, deleted, rescan}` -> `{events, project_changed}`: files changed on disk since the core
//!   read them (item 11's warm mode; the ty core only)
//! - `shutdown` -> `null`, then the sidecar exits 0.

use std::io::{BufRead, Write};
use std::time::Instant;

use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Info {
    pub checker: String,
    pub version: String,
    pub revision: String,
}

#[derive(Debug, Deserialize)]
struct Request {
    id: u64,
    method: String,
    #[serde(default)]
    params: Value,
}

/// A linked checker answering the protocol's methods after `initialize`.
pub trait Core: Sized {
    fn initialize(workspace: &str) -> Result<(Self, Info), String>;
    fn call(&mut self, method: &str, params: Value) -> Result<Value, String>;
}

/// Serves `C` over stdin/stdout until `shutdown` or EOF.
pub fn serve<C: Core>() -> std::io::Result<()> {
    let stdin = std::io::stdin();
    let mut out = std::io::stdout().lock();
    let mut core: Option<C> = None;
    for line in stdin.lock().lines() {
        let line = line?;
        if line.trim().is_empty() {
            continue;
        }
        let request: Request = match serde_json::from_str(&line) {
            Ok(r) => r,
            Err(e) => {
                eprintln!("malformed request: {e}");
                continue;
            }
        };
        let started = Instant::now();
        let answer = match (request.method.as_str(), core.as_mut()) {
            ("shutdown", _) => {
                writeln!(out, "{}", json!({"id": request.id, "result": null}))?;
                out.flush()?;
                return Ok(());
            }
            ("initialize", _) => {
                let workspace = request.params.get("workspace").and_then(Value::as_str).unwrap_or_default();
                C::initialize(workspace).map(|(c, info)| {
                    core = Some(c);
                    serde_json::to_value(info).unwrap_or(Value::Null)
                })
            }
            (_, None) => Err("not initialized".to_owned()),
            (method, Some(c)) => c.call(method, request.params),
        };
        let core_seconds = started.elapsed().as_secs_f64();
        let line = match answer {
            Ok(result) => json!({"id": request.id, "result": result, "core_seconds": core_seconds}),
            Err(message) => json!({"id": request.id, "error": {"message": message}}),
        };
        writeln!(out, "{line}")?;
        out.flush()?;
    }
    Ok(())
}
