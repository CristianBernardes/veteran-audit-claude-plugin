//! What the tests share.

use std::fs::{self, Permissions};
use std::os::unix::fs::{PermissionsExt, symlink};
use std::path::{Path, PathBuf};
use std::process::Command;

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

    pub fn git(&self, arguments: &[&str]) -> String {
        git(&self.root, arguments)
    }

    pub fn commit_all(&self) {
        self.git(&["add", "--all"]);
        self.git(&["commit", "--quiet", "--message", "test"]);
    }

    pub fn link(&self, relative: &str, destination: &Path) {
        symlink(destination, self.root.join(relative)).unwrap();
    }
}

/// Run Git as the person who owns the project, without the settings of this machine, and return what it printed.
pub fn git(folder: &Path, arguments: &[&str]) -> String {
    let output = Command::new("git")
        .args(["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"])
        .args(["-c", "core.hooksPath=/dev/null", "-C"])
        .arg(folder)
        .args(arguments)
        .output()
        .unwrap();
    assert!(output.status.success(), "{}", String::from_utf8_lossy(&output.stderr));
    String::from_utf8(output.stdout).unwrap()
}

/// A shell script that can be run.
pub fn script(path: &Path, text: &str) {
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    fs::write(path, format!("#!/bin/sh\n{text}\n")).unwrap();
    fs::set_permissions(path, Permissions::from_mode(0o755)).unwrap();
}
