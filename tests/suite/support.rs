//! What the tests share.

use std::fs;
use std::os::unix::fs::symlink;
use std::path::{Path, PathBuf};

use tempfile::TempDir;

/// Built in pieces so that secret scanners do not mistake the tests for a leak.
pub fn fake_github_token() -> String {
    format!("ghp_{}", "a1B2".repeat(9))
}

pub fn fake_aws_key() -> String {
    format!("AKIA{}", "ABCDEFGH".repeat(2))
}

/// A folder named `project`, inside a temporary one that is deleted in the end.
pub struct Project {
    outside: TempDir,
    pub root: PathBuf,
}

impl Project {
    pub fn new() -> Self {
        let outside = tempfile::tempdir().unwrap();
        let root = outside.path().canonicalize().unwrap().join("project");
        fs::create_dir(&root).unwrap();
        Self { outside, root }
    }

    /// The folder that holds the project.
    pub fn outside(&self) -> PathBuf {
        self.outside.path().canonicalize().unwrap()
    }

    pub fn write(&self, relative: &str, content: impl AsRef<[u8]>) -> PathBuf {
        let path = self.root.join(relative);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(&path, content).unwrap();
        path
    }

    pub fn link(&self, relative: &str, destination: &Path) {
        symlink(destination, self.root.join(relative)).unwrap();
    }
}
