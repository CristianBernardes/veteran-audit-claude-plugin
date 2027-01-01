//! Git calls that never run a program chosen by the audited repository.

use std::env;
use std::ffi::{OsStr, OsString};
use std::os::unix::ffi::OsStringExt;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::time::Duration;

use crate::errors::{AuditError, Result};
use crate::paths::resolve;
use crate::programs;

pub const NOWHERE: &str = "/dev/null";
const SAFE_SETTINGS: [(&str, &str); 2] = [("core.hooksPath", NOWHERE), ("core.fsmonitor", "false")];
/// Git downloads what is missing from a partial copy, with a program that the repository's own settings can choose.
const NO_DOWNLOADS: [(&str, &str); 2] = [("GIT_NO_LAZY_FETCH", "1"), ("GIT_ALLOW_PROTOCOL", "")];
const TIME_LIMIT: Duration = Duration::from_secs(60);
const MAX_MESSAGE: usize = 300;

/// Remove the `GIT_*` variables of the person's environment, which redirect Git elsewhere.
pub fn clean_environment(command: &mut Command) -> &mut Command {
    for (name, _) in env::vars_os().filter(|(name, _)| name.to_string_lossy().starts_with("GIT_")) {
        command.env_remove(name);
    }
    command.envs([("GIT_TERMINAL_PROMPT", "0"), ("GIT_OPTIONAL_LOCKS", "0"), ("LC_ALL", "C")])
}

/// The same limits for a scanner that calls Git by itself. Git reads them since version 2.31.
pub fn limit_git_of(scanner: &mut Command) -> &mut Command {
    clean_environment(scanner).envs(NO_DOWNLOADS).env("GIT_CONFIG_COUNT", SAFE_SETTINGS.len().to_string());
    for (number, (name, value)) in SAFE_SETTINGS.iter().enumerate() {
        scanner.env(format!("GIT_CONFIG_KEY_{number}"), name).env(format!("GIT_CONFIG_VALUE_{number}"), value);
    }
    scanner
}

pub fn program() -> Result<PathBuf> {
    programs::find_program("git")
        .ok_or_else(|| AuditError::new("git_missing", "Git is not installed or is not on the PATH."))
}

fn run_git<S: AsRef<OsStr>>(folder: &Path, arguments: &[S]) -> Result<Output> {
    let mut command = Command::new(program()?);
    clean_environment(&mut command).envs(NO_DOWNLOADS).arg("--no-pager");
    for (name, value) in SAFE_SETTINGS {
        command.arg("-c").arg(format!("{name}={value}"));
    }
    command.arg("-C").arg(folder).args(arguments);
    programs::run(&mut command, TIME_LIMIT)
        .map_err(|error| AuditError::new("git_failed", error.to_string()))?
        .ok_or_else(|| AuditError::new("git_timeout", "Git took too long."))
}

/// What Git printed, or its explanation as an error.
pub fn output_of(folder: &Path, arguments: &[&str]) -> Result<Vec<u8>> {
    let output = run_git(folder, arguments)?;
    if output.status.success() { Ok(output.stdout) } else { Err(failure("git_failed", &output)) }
}

fn failure(code: &'static str, output: &Output) -> AuditError {
    let message = message_of(output);
    AuditError::new(code, if message.is_empty() { "Git failed without an explanation.".to_owned() } else { message })
}

/// Git's explanation, cut short because the audited repository can write part of it.
fn message_of(output: &Output) -> String {
    String::from_utf8_lossy(&output.stderr).trim().chars().take(MAX_MESSAGE).collect()
}

/// The root of the repository that holds `folder`, or None when there is none.
///
/// Any other failure is an error: a repository that Git refuses to open must not be
/// mistaken for a folder without version control.
pub fn find_repository(folder: &Path) -> Result<Option<PathBuf>> {
    interpret_repository(folder, &run_git(folder, &["rev-parse", "--show-toplevel"])?)
}

/// What the answer of `git rev-parse --show-toplevel` in `folder` means.
pub fn interpret_repository(folder: &Path, output: &Output) -> Result<Option<PathBuf>> {
    if !output.status.success() {
        let is_absent = message_of(output).contains("not a git repository");
        return if is_absent { Ok(None) } else { Err(failure("git_refused", output)) };
    }
    let printed = output.stdout.strip_suffix(b"\n").unwrap_or(&output.stdout);
    let root = PathBuf::from(OsString::from_vec(printed.to_vec()));
    let refuse = |message: &str| AuditError::new("git_refused", message);
    let (real_folder, real_root) = (resolve(folder), resolve(&root));
    // The repository's own settings can name another folder, and the report would be saved there.
    match (real_folder, real_root) {
        (Ok(folder), Ok(real_root)) if folder.starts_with(&real_root) => Ok(Some(root)),
        _ => Err(refuse("The repository's settings point to a folder outside it.")),
    }
}

/// The checked out commit, or None in a repository without commits.
pub fn current_commit(folder: &Path) -> Result<Option<String>> {
    let output = run_git(folder, &["rev-parse", "--verify", "--quiet", "HEAD"])?;
    Ok(output.status.success().then(|| String::from_utf8_lossy(&output.stdout).trim().to_owned()))
}

/// Whether Git leaves the path out. A tracked file never counts as ignored.
pub fn is_ignored(repository: &Path, path: &Path) -> Result<bool> {
    let output =
        run_git(repository, &[OsStr::new("check-ignore"), OsStr::new("--quiet"), OsStr::new("--"), path.as_os_str()])?;
    match output.status.code() {
        Some(0) => Ok(true),
        Some(1) => Ok(false),
        _ => Err(failure("git_failed", &output)),
    }
}
