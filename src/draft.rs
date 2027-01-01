//! Builds a complete report from the results, for an agent without our plugin.
//!
//! A smaller model forgets findings while it writes, or gives up and writes wherever it likes.
//! With this draft, the first thing it saves is already whole. All it has to do is translate.

use chrono::Local;
use indexmap::IndexSet;
use serde::Serialize;

use crate::contracts::{Finding, Note, Outcome, Totals, Verdict, name_of};
use crate::markdown::one_line;
use crate::report::place_of;
use crate::severity::Severity;

const FIRST_TO_FIX: usize = 3;

/// The name of a value as words, such as `not verified`.
fn words(value: &impl Serialize) -> String {
    name_of(value).replace(['_', '-'], " ").to_lowercase()
}

fn capitalized(text: &str) -> String {
    let mut letters = text.chars();
    letters.next().map(|first| first.to_uppercase().chain(letters).collect()).unwrap_or_default()
}

fn bullets(lines: impl IntoIterator<Item = String>) -> Vec<String> {
    or_else(lines.into_iter().map(|line| format!("- {line}")).collect(), "- None.")
}

fn or_else(lines: Vec<String>, absence: &str) -> Vec<String> {
    if lines.is_empty() { vec![absence.to_owned()] } else { lines }
}

fn listed(names: &[String]) -> String {
    if names.is_empty() { "none".to_owned() } else { names.join(", ") }
}

/// The remarks, once each, because the groups repeat those of the others.
fn cite(notes: &[Note]) -> Vec<String> {
    let remarks: IndexSet<_> = notes.iter().map(|note| format!("{} (`{}`)", one_line(&note.text), note.file)).collect();
    bullets(remarks)
}

fn summary(findings: &[Finding], totals: &Totals) -> Vec<String> {
    let counts: Vec<_> = totals.iter().map(|(level, number)| format!("{number} {}", words(level))).collect();
    let mut worst: Vec<_> = findings.iter().collect();
    worst.sort_by_key(|finding| finding.severity);
    let first = worst.iter().take(FIRST_TO_FIX).enumerate();
    let first = first
        .map(|(position, item)| format!("{}. {} (`{}`)", position + 1, one_line(&item.title), place_of(item)))
        .collect();
    let mut lines = vec![format!("{} findings: {}.", findings.len(), counts.join(", "))];
    lines.extend(["", "Fix first:", ""].map(str::to_owned));
    lines.extend(or_else(first, "Nothing."));
    lines
}

fn describe(finding: &Finding) -> Vec<String> {
    let is_unsure = |verdict: &&Verdict| matches!(verdict, Verdict::Uncertain | Verdict::NotVerified);
    let doubt = finding.verdict.as_ref().filter(is_unsure).map(|verdict| format!(" ({})", words(verdict)));
    let weakness = finding.cwe.as_ref().map(|cwe| format!(", {cwe}"));
    let (title, place) = (one_line(&finding.title), place_of(finding));
    let mut lines =
        vec![format!("**{title}** (`{place}`{}){}", weakness.unwrap_or_default(), doubt.unwrap_or_default())];
    let details =
        [("Reason", Some(&finding.reason)), ("Scenario", finding.scenario.as_ref()), ("Fix", finding.fix.as_ref())];
    for (name, detail) in details {
        lines.extend(detail.filter(|text| !text.is_empty()).map(|text| format!("- {name}: {}", one_line(text))));
    }
    let sources: Vec<_> = finding.sources.iter().cloned().collect();
    lines.extend([format!("- Sources: {}", sources.join(", ")), String::new()]);
    lines
}

fn details(findings: &[Finding]) -> Vec<String> {
    let mut lines = Vec::new();
    for level in Severity::ALL {
        let mut chosen = findings.iter().filter(|finding| finding.severity == level).peekable();
        if chosen.peek().is_some() {
            lines.extend([format!("### {}", capitalized(&words(&level))), String::new()]);
            lines.extend(chosen.flat_map(describe));
        }
    }
    or_else(lines, "None.")
}

fn coverage(outcome: &Outcome) -> Vec<String> {
    let facts = &outcome.coverage.planned;
    let read = outcome.coverage.files_read.map_or_else(|| "not recorded".to_owned(), |number| number.to_string());
    let left_out: Vec<_> =
        facts.left_out.iter().map(|(reason, number)| format!("{number} {}", words(reason))).collect();
    let scanners = facts.scanners.iter().map(|scanner| format!("{} ({})", scanner.name.name(), words(&scanner.status)));
    let scanners: Vec<_> = scanners.collect();
    let mut lines = vec![
        format!("Depth: {}", name_of(&facts.depth)),
        format!("Source files: {}, planned: {}, read: {read}", facts.source_files, facts.files_planned),
        format!("Reading limits: {}", words(&facts.reading_limits)),
        format!("Files left out because they hold secrets: {}", facts.files_with_secrets_not_read.len()),
        format!("Files left out for other reasons: {}", listed(&left_out)),
    ];
    if facts.too_many_files {
        lines.push("The project has more files than the limit, so the rest was not seen".to_owned());
    }
    lines.extend([
        format!("Files where the project tells scanners what to ignore: {}", listed(&facts.excluded_by_the_project)),
        format!("Scanners: {}", listed(&scanners)),
        format!("Missing answers: {}", listed(&outcome.coverage.missing_answers)),
        format!("Findings refuted: {}, rejected: {}", outcome.refuted, outcome.rejected),
    ]);
    bullets(lines)
}

fn pillars(outcome: &Outcome) -> Vec<String> {
    let rows = outcome.pillars.iter();
    let rows = rows.map(|(name, state)| format!("| {} | {} |", capitalized(&words(name)), capitalized(&words(state))));
    ["| Pillar | State |", "|---|---|"].map(str::to_owned).into_iter().chain(rows).collect()
}

/// The whole report, in English. `target` is what the person asked to audit.
pub fn build(outcome: &Outcome, target: &str) -> String {
    let identification = bullets([
        format!("Date: {}", Local::now().format("%Y-%m-%d")),
        format!("Commit: {}", outcome.commit.as_deref().unwrap_or("none")),
        format!("Target: {target}"),
    ]);
    let sections = [
        ("Summary", summary(&outcome.findings, &outcome.totals)),
        ("Pillars", pillars(outcome)),
        ("Findings", details(&outcome.findings)),
        ("Strengths", cite(&outcome.strengths)),
        ("Not proven", cite(&outcome.set_aside)),
        ("Coverage", coverage(outcome)),
        ("Identification", identification),
    ];
    let sections = sections.map(|(title, lines)| format!("## {title}\n\n{}\n", lines.join("\n")));
    format!("# Veteran Audit\n\n{}", sections.join("\n"))
}
