//! What the tests share.

use std::fs::{self, Permissions};
use std::io::Write;
use std::os::unix::fs::{PermissionsExt, symlink};
use std::path::{Path, PathBuf};
use std::process::{Command, Output, Stdio};

use serde_json::{Value, json};
use tempfile::TempDir;
use veteran_audit::contracts::Finding;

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
    let draft = path.with_extension("draft");
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    fs::write(&draft, format!("#!/bin/sh\n{text}\n")).unwrap();
    fs::set_permissions(&draft, Permissions::from_mode(0o755)).unwrap();
    copy(&draft, path);
    fs::remove_file(draft).unwrap();
}

/// Copy a file or a folder with another program. Linux refuses to run a file that is open for writing, and a program
/// that another test starts at the same moment would keep open what this one is writing.
pub fn copy(source: &Path, destination: &Path) {
    assert!(Command::new("cp").arg("-R").args([source, destination]).status().unwrap().success());
}

/// A finding that was already accepted, with some fields changed by the test.
pub fn finding(changes: Value) -> Finding {
    let mut fields = json!({
        "id": "V1", "pillar": "security", "severity": "high", "file": "a.py", "line": 1,
        "title": "Problem", "reason": "Because", "sources": ["auditor-code"],
    });
    merge(&mut fields, changes);
    serde_json::from_value(fields).unwrap()
}

/// Write the fields of `changes` over those of `fields`.
pub fn merge(fields: &mut Value, changes: Value) {
    let Value::Object(changes) = changes else { panic!("the changes must be an object") };
    fields.as_object_mut().unwrap().extend(changes);
}

/// The coverage of a planned audit, with some fields changed by the test.
pub fn coverage(changes: Value) -> Value {
    let mut fields = json!({
        "depth": "standard", "source_files": 6, "files_planned": 9, "files_with_secrets_not_read": [], "scanners": [],
        "reading_limits": "only_requested", "excluded_by_the_project": [], "left_out": {}, "too_many_files": false,
    });
    merge(&mut fields, changes);
    fields
}

/// Our real program, with its temporary files in a folder of the test.
pub fn program(temporary: &Path) -> Command {
    let mut command = Command::new(env!("CARGO_BIN_EXE_veteran-audit"));
    command.env("TMPDIR", temporary);
    command
}

/// Run a hook as Claude Code does, with the event in the standard input.
pub fn hook(command: &mut Command, name: &str, event: &str) -> Output {
    let command = command.args(["hook", name]).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
    let mut running = command.spawn().unwrap();
    running.stdin.take().unwrap().write_all(event.as_bytes()).unwrap();
    running.wait_with_output().unwrap()
}

/// What a hook printed, or None when it had nothing to say.
pub fn reply_of(output: &Output) -> Option<Value> {
    assert!(output.status.success(), "{}", String::from_utf8_lossy(&output.stderr));
    (!output.stdout.is_empty()).then(|| serde_json::from_slice(&output.stdout).unwrap())
}
