//! Keeps our agents inside the audited project, and records what they read.
//!
//! Text in the project may try to make an agent read something else, such as a private key.
//! The hook decides by the path alone, so no text can talk it out of the rule.

use std::collections::BTreeSet;
use std::env;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

use caseless::default_case_fold_str;
use regex::Regex;
use serde::Deserialize;
use serde_json::{Map, Value};
use unicode_normalization::UnicodeNormalization;

use super::{decide, is_ours};
use crate::contracts::State;
use crate::errors::{AuditError, Result};
use crate::paths::{expand_home, resolve, text, without_parents};
use crate::workspace::{self, ASSIGNMENTS, PLAN, READ_LOG, REPORT, STATE};

static WAY_OUT: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?s)\*.*\.\.|[{,]\s*[/~]|[{,]\s*\.\.").expect("valid pattern"));

#[derive(Deserialize)]
struct Event {
    tool_name: String,
    cwd: PathBuf,
    #[serde(default)]
    tool_input: Map<String, Value>,
}

impl Event {
    /// An argument of the tool, or an empty text when it was not given.
    fn input(&self, name: &str) -> Result<&str> {
        match self.tool_input.get(name) {
            None | Some(Value::Null) => Ok(""),
            Some(Value::String(text)) => Ok(text),
            Some(_) => Err(AuditError::new("invalid_event", format!("`{name}` is not a text."))),
        }
    }

    fn is(&self, tool: &str) -> bool {
        self.tool_name == tool
    }
}

/// The decision and its reason.
type Judgement = (&'static str, &'static str);

/// What Claude Code must do about the event, or None to leave it to the person's own settings.
pub fn judge(event: Value) -> Option<Value> {
    let is_ours = is_ours(event["agent_type"].as_str());
    let judge = || match serde_json::from_value::<Event>(event) {
        Ok(event) if event.is("Write") => judge_write(&event),
        Ok(event) if is_ours => judge_read(&event),
        Ok(_) => Ok(None),
        Err(error) => Err(AuditError::new("invalid_event", error.to_string())),
    };
    let judgement = match catch_unwind(AssertUnwindSafe(judge)) {
        Ok(Ok(judgement)) => judgement,
        // A guard that fails must close the door to our agents, not open it. The session keeps its own settings.
        _ => is_ours.then_some(("deny", "The audit could not check this reading. Go on without it.")),
    };
    judgement.map(|(decision, reason)| decide(decision, reason))
}

/// An audit in progress and the project that it covers.
struct Audit {
    run: PathBuf,
    project: PathBuf,
}

/// The audits in progress. A folder of another user, or an audit that is still starting, does not count.
fn open_audits() -> Vec<Audit> {
    let entries = fs::read_dir(env::temp_dir()).into_iter().flatten().flatten();
    let ours = entries.filter(|entry| entry.file_name().to_string_lossy().starts_with(workspace::PREFIX));
    ours.filter_map(|entry| {
        let run = workspace::find(&entry.path()).ok()?;
        let state: State = workspace::read_json(&run.join(STATE)).ok()?;
        let project = resolve(Path::new(&state.project)).ok()?;
        Some(Audit { run, project })
    })
    .collect()
}

/// Every place the tool could open. With a link before `..`, two readings of the same path differ.
fn requested_paths(event: &Event) -> Result<BTreeSet<PathBuf>> {
    let (file, folder) = (event.input("file_path")?, event.input("path")?);
    let given = if file.is_empty() { folder } else { file };
    let mut path = event.cwd.join(expand_home(given.trim())?);
    if event.is("Glob") {
        // Glob accepts a folder inside the pattern, which could point anywhere.
        let fixed = event.input("pattern")?.split('*').next().unwrap_or_default();
        path = path.join(expand_home(fixed.trim())?);
    }
    [path.clone(), without_parents(&path)].iter().map(|path| resolve(path).map_err(AuditError::on(path))).collect()
}

/// A pattern may hide a way out after its first wildcard, where `requested_paths` cannot follow it.
fn leaves_the_folder(event: &Event) -> Result<bool> {
    Ok(event.is("Glob") && WAY_OUT.is_match(event.input("pattern")?))
}

/// macOS opens `.ENV` as `.env`, and writes accents in two ways.
fn as_the_disk_sees(path: &Path) -> PathBuf {
    PathBuf::from(default_case_fold_str(&text(path).nfc().collect::<String>()))
}

/// Whether the answer would hold text of a file with a secret. The names of the files are harmless.
fn shows_a_secret(event: &Event, paths: &BTreeSet<PathBuf>, secret_files: &[PathBuf]) -> Result<bool> {
    let wanted: Vec<_> = paths.iter().map(|path| as_the_disk_sees(path)).collect();
    if event.is("Read") {
        return Ok(wanted.iter().any(|path| secret_files.contains(path)));
    }
    let shows_lines = event.is("Grep") && event.input("output_mode")? == "content";
    Ok(shows_lines && secret_files.iter().any(|file| wanted.iter().any(|path| file.starts_with(path))))
}

fn files_with_secrets(audit: &Audit) -> Result<Vec<PathBuf>> {
    // Only what this hook needs, because it runs at every reading.
    #[derive(Deserialize)]
    struct Plan {
        coverage: Coverage,
    }
    #[derive(Deserialize)]
    struct Coverage {
        files_with_secrets_not_read: Vec<PathBuf>,
    }
    let path = audit.run.join(PLAN);
    if !path.is_file() {
        return Ok(Vec::new());
    }
    let names = workspace::read_json::<Plan>(&path)?.coverage.files_with_secrets_not_read;
    Ok(names.iter().map(|name| as_the_disk_sees(&audit.project.join(name))).collect())
}

fn record(audit: &Audit, paths: &BTreeSet<PathBuf>) -> Result<()> {
    let files = paths.iter().filter(|path| path.is_file());
    let names: Vec<_> = files.filter_map(|path| path.strip_prefix(&audit.project).ok()).map(text).collect();
    if names.is_empty() {
        return Ok(());
    }
    let log = audit.run.join(READ_LOG);
    // In a single write, because several agents read at the same time.
    let lines = names.join(
        "
",
    ) + "
";
    let append = || OpenOptions::new().create(true).append(true).open(&log)?.write_all(lines.as_bytes());
    append().map_err(AuditError::on(&log))
}

fn judge_read(event: &Event) -> Result<Option<Judgement>> {
    let audits = open_audits();
    if audits.is_empty() {
        return Ok(None);
    }
    let paths = requested_paths(event)?;
    let are_all_in = |folder: PathBuf| paths.iter().all(|path| path.parent() == Some(&folder));
    if audits.iter().any(|audit| are_all_in(audit.run.join(ASSIGNMENTS))) {
        return Ok(Some(("allow", "Instructions of the audit.")));
    }
    // An audit that was interrupted stays open, so more than one may cover the same project.
    let covers = |audit: &&Audit| paths.iter().all(|path| path.starts_with(&audit.project));
    let covering: Vec<_> = audits.iter().filter(covers).collect();
    if covering.is_empty() || leaves_the_folder(event)? {
        return Ok(Some(("deny", "Outside the audited project. Stay inside it.")));
    }
    for audit in &covering {
        if shows_a_secret(event, &paths, &files_with_secrets(audit)?)? {
            return Ok(Some((
                "deny",
                "This would show a file that holds a secret, so no agent reads it. Go on without it. To search a \
                 folder that has one, use the output mode `files_with_matches`, or search the other files one by one.",
            )));
        }
    }
    if event.is("Read") {
        for audit in covering {
            record(audit, &paths)?;
        }
    }
    Ok(Some(("allow", "File of the audited project.")))
}

/// The session may write one file without a question: the draft of the report.
fn judge_write(event: &Event) -> Result<Option<Judgement>> {
    let paths = requested_paths(event)?;
    let reports: BTreeSet<_> = open_audits().into_iter().map(|audit| audit.run.join(REPORT)).collect();
    Ok(paths.is_subset(&reports).then_some(("allow", "Draft of the audit report.")))
}
