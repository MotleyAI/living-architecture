//! Embeds, and prints, the git revision Cargo.lock resolves the checker to.

use std::path::Path;

fn main() {
    let lock = Path::new(env!("CARGO_MANIFEST_DIR")).join("../Cargo.lock");
    println!("cargo:rerun-if-changed={}", lock.display());
    let text = std::fs::read_to_string(&lock).unwrap_or_default();
    let revision = text
        .split("[[package]]")
        .find(|block| block.contains("name = \"ty_python_semantic\"\n"))
        .and_then(|block| block.lines().find_map(|l| l.strip_prefix("source = \"")))
        .and_then(|source| source.trim_end_matches('"').rsplit_once('#').map(|(_, rev)| rev.to_owned()))
        .unwrap_or_else(|| "unresolved".to_owned());
    println!("cargo:rustc-env=CHECKER_REVISION={revision}");
    println!("cargo:warning=ty_python_semantic resolved to {revision}");
}
