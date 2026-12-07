//! The pyrefly core: answers the sidecar protocol from a linked pyrefly.

use checker_spike_contract::{Core, Info};
use serde_json::Value;

pub const CHECKER: &str = "pyrefly";
pub const VERSION: &str = "1.5.2";
pub const REVISION: &str = env!("CHECKER_REVISION");

pub struct PyreflyCore {
    pub workspace: String,
}

impl Core for PyreflyCore {
    fn initialize(workspace: &str) -> Result<(Self, Info), String> {
        let info = Info { checker: CHECKER.to_owned(), version: VERSION.to_owned(), revision: REVISION.to_owned() };
        Ok((PyreflyCore { workspace: workspace.to_owned() }, info))
    }

    fn call(&mut self, method: &str, _params: Value) -> Result<Value, String> {
        Err(format!("not implemented: {method}"))
    }
}
