//! Tells an agent without our plugin what to do next, so that the order never depends on its memory.
//!
//! Smaller models skip steps of a long page of instructions, but they follow the last thing they read.

use std::env;
use std::fs;
use std::path::Path;

use crate::answers::{self, VERIFIER};
use crate::contracts::Adapter;
use crate::errors::{AuditError, Result};
use crate::workspace::{ASSIGNMENTS, DRAFT, MERGED, REPORT};

/// The step that has just ended.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Step {
    Plan,
    Scan,
    Check,
    Merge { to_verify: usize },
    Finish,
    Save,
}

/// The line that runs a step of this same program.
pub fn command(step: &str, run: &Path) -> Result<String> {
    let program = env::current_exe().map_err(AuditError::on(Path::new("veteran-audit")))?;
    Ok(format!("\"{}\" {step} \"{}\"", program.display(), run.display()))
}

fn do_assignment(run: &Path, name: &str) -> String {
    let path = run.join(ASSIGNMENTS).join(name);
    format!("Read the whole file {}.md and do exactly what it says. Do not skip it.", path.display())
}

fn run_command(step: &str, run: &Path) -> Result<String> {
    Ok(format!("Run {}", command(step, run)?))
}

/// Save first and translate later, so that what the project receives is whole from the start.
fn save_the_draft(run: &Path) -> Result<String> {
    Ok(format!(
        "The whole report is already written, in English. Before changing it, run {}, with --create if the person \
         allowed the folder. Never create a folder or write in the project yourself.",
        command("save", run)?
    ))
}

fn translate_or_close(run: &Path) -> Result<String> {
    let report = run.join(REPORT);
    let read = |name: &str| fs::read(run.join(name)).map_err(AuditError::on(&run.join(name)));
    if read(REPORT)? != read(DRAFT)? {
        return run_command("close", run);
    }
    Ok(format!(
        "The report is safe. Now rewrite {} in the person's language, keeping every finding and every `file:line`, \
         and run {} again. If they speak English, run {} instead.",
        report.display(),
        command("save", run)?,
        command("close", run)?
    ))
}

fn next_reading_or(run: &Path, step: Step, following: &str) -> Result<String> {
    let missing = answers::missing(run)?;
    let Some(name) = missing.first() else { return run_command(following, run) };
    let work = do_assignment(run, name);
    Ok(if step == Step::Scan {
        work
    } else {
        format!("If you were started for this assignment alone, stop. Otherwise: {work}")
    })
}

/// The instruction that follows `step`, or None for an agent that has our plugin.
pub fn next_step(run: &Path, step: Step) -> Result<Option<String>> {
    if Adapter::in_use(run)?.has_hooks() {
        return Ok(None);
    }
    let after_the_answers = if run.join(MERGED).is_file() { "finish" } else { "merge" };
    let instruction = match step {
        Step::Plan => run_command("scan", run),
        Step::Scan | Step::Check => next_reading_or(run, step, after_the_answers),
        Step::Merge { to_verify: 0 } => run_command("finish", run),
        Step::Merge { .. } => Ok(do_assignment(run, VERIFIER)),
        Step::Finish => save_the_draft(run),
        Step::Save => translate_or_close(run),
    };
    instruction.map(Some)
}
