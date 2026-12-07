//! Embeds, and prints, the commit of the vendored checker checkout (`py/vendor.py`).

use std::path::Path;

fn main() {
    let head = Path::new(env!("CARGO_MANIFEST_DIR")).join("../vendor/pyrefly/.git/HEAD");
    println!("cargo:rerun-if-changed={}", head.display());
    let revision = std::fs::read_to_string(&head)
        .ok()
        .map(|text| text.trim().to_owned())
        .filter(|text| text.len() == 40 && text.chars().all(|c| c.is_ascii_hexdigit()))
        .unwrap_or_else(|| "unresolved".to_owned());
    println!("cargo:rustc-env=CHECKER_REVISION={revision}");
    println!("cargo:warning=pyrefly checkout at {revision}");
}
