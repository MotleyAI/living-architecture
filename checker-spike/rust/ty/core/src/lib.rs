//! The ty core: answers the sidecar protocol from a linked ty.

use checker_spike_contract::{Core, Info};
use serde_json::Value;

pub const CHECKER: &str = "ty";
pub const VERSION: &str = "1.2.0";
pub const REVISION: &str = env!("CHECKER_REVISION");

pub struct TyCore {
    pub workspace: String,
}

impl Core for TyCore {
    fn initialize(workspace: &str) -> Result<(Self, Info), String> {
        let info = Info { checker: CHECKER.to_owned(), version: VERSION.to_owned(), revision: REVISION.to_owned() };
        Ok((TyCore { workspace: workspace.to_owned() }, info))
    }

    fn call(&mut self, method: &str, _params: Value) -> Result<Value, String> {
        Err(format!("not implemented: {method}"))
    }
}
