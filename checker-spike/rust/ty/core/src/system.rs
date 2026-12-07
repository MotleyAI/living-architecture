//! The OS file system with the session's opened texts laid over it.

use std::any::Any;
use std::collections::HashMap;
use std::sync::{Arc, Mutex};

use ruff_db::file_revision::FileRevision;
use ruff_db::files::FilePath;
use ruff_db::system::walk_directory::WalkDirectoryBuilder;
use ruff_db::system::{
    CommandExecutor, DirectoryEntry, FileType, Metadata, OsSystem, Result, System, SystemPath, SystemPathBuf,
    SystemVirtualPath, WhichResult, WritableSystem,
};
use ruff_notebook::{Notebook, NotebookError};
use ruff_python_ast::PySourceType;

/// The opened texts by path, each with the revision it was set at.
#[derive(Debug, Default)]
pub struct Overlay {
    files: Mutex<HashMap<SystemPathBuf, (Arc<str>, u128)>>,
    revision: Mutex<u128>,
}

impl Overlay {
    pub fn set(&self, path: SystemPathBuf, text: &str) {
        let mut revision = self.revision.lock().unwrap();
        *revision += 1;
        self.files.lock().unwrap().insert(path, (Arc::from(text), *revision));
    }

    fn get(&self, path: &SystemPath) -> Option<(Arc<str>, u128)> {
        self.files.lock().unwrap().get(path).cloned()
    }

    fn children(&self, dir: &SystemPath) -> Vec<SystemPathBuf> {
        let files = self.files.lock().unwrap();
        files.keys().filter(|p| p.parent() == Some(dir)).cloned().collect()
    }
}

#[derive(Debug, Clone)]
pub struct OverlaySystem {
    native: OsSystem,
    overlay: Arc<Overlay>,
}

impl OverlaySystem {
    pub fn new(native: OsSystem, overlay: Arc<Overlay>) -> Self {
        Self { native, overlay }
    }
}

// The revision base keeps overlay revisions apart from the OS's modification-time revisions.
const OVERLAY_REVISION: u128 = 1 << 120;

impl System for OverlaySystem {
    fn path_metadata(&self, path: &SystemPath) -> Result<Metadata> {
        match self.overlay.get(path) {
            Some((_, revision)) => Ok(Metadata::new(FileRevision::new(OVERLAY_REVISION + revision), None, FileType::File)),
            None => self.native.path_metadata(path),
        }
    }

    fn canonicalize_path(&self, path: &SystemPath) -> Result<SystemPathBuf> {
        if self.overlay.get(path).is_some() {
            return Ok(path.to_path_buf());
        }
        self.native.canonicalize_path(path)
    }

    fn is_same_file(&self, first: &SystemPath, second: &SystemPath) -> Result<bool> {
        if self.overlay.get(first).is_some() || self.overlay.get(second).is_some() {
            return Ok(first == second);
        }
        self.native.is_same_file(first, second)
    }

    fn is_file_open(&self, path: &FilePath) -> bool {
        matches!(path, FilePath::System(p) if self.overlay.get(p).is_some())
    }

    fn source_type(&self, _path: &SystemPath) -> Option<PySourceType> {
        None
    }

    fn virtual_path_source_type(&self, _path: &SystemVirtualPath) -> Option<PySourceType> {
        None
    }

    fn read_to_string(&self, path: &SystemPath) -> Result<String> {
        match self.overlay.get(path) {
            Some((text, _)) => Ok(text.to_string()),
            None => self.native.read_to_string(path),
        }
    }

    fn read_to_notebook(&self, path: &SystemPath) -> std::result::Result<Notebook, NotebookError> {
        match self.overlay.get(path) {
            Some((text, _)) => Notebook::from_source_code(&text),
            None => self.native.read_to_notebook(path),
        }
    }

    fn read_virtual_path_to_string(&self, path: &SystemVirtualPath) -> Result<String> {
        self.native.read_virtual_path_to_string(path)
    }

    fn read_virtual_path_to_notebook(&self, path: &SystemVirtualPath) -> std::result::Result<Notebook, NotebookError> {
        self.native.read_virtual_path_to_notebook(path)
    }

    fn which(&self, name: &str) -> WhichResult {
        self.native.which(name)
    }

    fn current_directory(&self) -> &SystemPath {
        self.native.current_directory()
    }

    fn user_config_directory(&self) -> Option<SystemPathBuf> {
        self.native.user_config_directory()
    }

    fn cache_dir(&self) -> Option<SystemPathBuf> {
        self.native.cache_dir()
    }

    /// The directory's entries on disk plus the opened files in it that are not on disk.
    fn read_directory<'a>(
        &'a self,
        path: &SystemPath,
    ) -> Result<Box<dyn Iterator<Item = Result<DirectoryEntry>> + 'a>> {
        let extra: Vec<Result<DirectoryEntry>> = self
            .overlay
            .children(path)
            .into_iter()
            .filter(|p| self.native.path_metadata(p).is_err())
            .map(|p| Ok(DirectoryEntry::new(p, FileType::File)))
            .collect();
        let native = self.native.read_directory(path)?;
        Ok(Box::new(native.chain(extra)))
    }

    fn walk_directory(&self, path: &SystemPath) -> WalkDirectoryBuilder {
        self.native.walk_directory(path)
    }

    fn as_writable(&self) -> Option<&dyn WritableSystem> {
        self.native.as_writable()
    }

    fn as_any(&self) -> &dyn Any {
        self
    }

    fn as_any_mut(&mut self) -> &mut dyn Any {
        self
    }

    fn env_var(&self, name: &str) -> std::result::Result<String, std::env::VarError> {
        self.native.env_var(name)
    }

    fn command_executor(&self) -> Option<&dyn CommandExecutor> {
        self.native.command_executor()
    }

    fn dyn_clone(&self) -> Box<dyn System> {
        Box::new(self.clone())
    }
}
