//! basedpyright's environment settings as ty options, for a project configured for basedpyright only.

use std::path::Path;

use serde_json::Value;

/// The `[tool.basedpyright]` / `[tool.pyright]` table of `pyproject.toml`, else `pyrightconfig.json`, as JSON (empty
/// when there is none); `None` when `pyproject.toml` configures ty.
fn pyright_settings(root: &Path) -> Option<Value> {
    if let Ok(text) = std::fs::read_to_string(root.join("pyrightconfig.json")) {
        return serde_json::from_str(&text).ok();
    }
    let empty = Value::Object(serde_json::Map::new());
    let Ok(text) = std::fs::read_to_string(root.join("pyproject.toml")) else { return Some(empty) };
    let Ok(pyproject) = text.parse::<toml::Table>() else { return Some(empty) };
    let Some(tool) = pyproject.get("tool").and_then(|t| t.as_table()) else { return Some(empty) };
    if tool.contains_key("ty") {
        return None;
    }
    match tool.get("basedpyright").or_else(|| tool.get("pyright")) {
        Some(table) => serde_json::to_value(table).ok(),
        None => Some(empty),
    }
}

/// ty's `[environment]` options for basedpyright's `venvPath`/`venv`, `pythonVersion`, `extraPaths` and `stubPath`
/// (default `typings`), as TOML; `None` when the project configures ty itself or nothing applies.
pub fn environment_toml(root: &Path) -> Option<String> {
    if root.join("ty.toml").is_file() {
        return None;
    }
    let settings = pyright_settings(root)?;
    let text = |key: &str| settings.get(key).and_then(Value::as_str).map(str::to_owned);
    let quote = |path: &Path| serde_json::to_string(&path.to_string_lossy()).unwrap_or_default();
    let mut lines = vec!["[environment]".to_owned()];
    if let Some(venv) = text("venv") {
        let base = text("venvPath").map_or_else(|| root.to_path_buf(), |p| root.join(p));
        lines.push(format!("python = {}", quote(&base.join(venv))));
    }
    if let Some(version) = text("pythonVersion") {
        lines.push(format!("python-version = {}", serde_json::to_string(&version).unwrap_or_default()));
    }
    let mut extra: Vec<String> = settings
        .get("extraPaths")
        .and_then(Value::as_array)
        .map(|a| a.iter().filter_map(Value::as_str).map(|p| quote(&root.join(p))).collect())
        .unwrap_or_default();
    let stubs = root.join(text("stubPath").unwrap_or_else(|| "typings".to_owned()));
    if stubs.is_dir() {
        extra.push(quote(&stubs));
    }
    if !extra.is_empty() {
        lines.push(format!("extra-paths = [{}]", extra.join(", ")));
    }
    (lines.len() > 1).then(|| lines.join("\n") + "\n")
}
