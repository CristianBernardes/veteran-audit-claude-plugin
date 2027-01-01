//! Accepts a finding only when the file, the line and the quoted code really exist.

use std::borrow::Cow;
use std::collections::BTreeSet;
use std::fs;
use std::path::Path;
use std::sync::LazyLock;

use regex::Regex;
use serde_json::Value;

use crate::contracts::{Finding, RejectionReason};
use crate::groups::Pillar;
use crate::masking::mask;
use crate::paths::resolve;
use crate::severity::Severity;
use crate::sources::RawFinding;

pub const NEARBY_LINES: usize = 3;
/// What ends a line for the program of each agent, when it copies a quote.
const LINE_ENDS: [char; 10] = ['\n', '\r', '\x0b', '\x0c', '\x1c', '\x1d', '\x1e', '\u{85}', '\u{2028}', '\u{2029}'];

static CWE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^CWE-[0-9]+$").expect("valid pattern"));

/// The file as a path relative to the project, or None if it is not a file in it. `root` is a real path.
pub fn locate(root: &Path, name: &str) -> Option<String> {
    if name.is_empty() {
        return None;
    }
    let path = resolve(&root.join(name)).ok()?;
    let relative = path.strip_prefix(root).ok()?.to_str()?;
    path.is_file().then(|| relative.to_owned())
}

/// The file and the line of the finding, after confirming that both exist.
fn validate_place(
    finding: &RawFinding,
    root: &Path,
    project_files: &BTreeSet<String>,
) -> Result<(String, Option<usize>), RejectionReason> {
    let name = finding.fields["file"].as_str().unwrap_or_default();
    let file = locate(root, name).ok_or(RejectionReason::FileNotFound)?;
    if !project_files.contains(&file) {
        return Err(RejectionReason::NotAProjectFile); // Such as a local .env that Git ignores.
    }
    if finding.whole_file {
        return Ok((file, None)); // A vulnerable package, for instance, belongs to the whole lockfile.
    }
    let content = fs::read(root.join(&file)).map_err(|_| RejectionReason::FileNotFound)?;
    let line = finding.fields["line"].as_u64().and_then(|line| usize::try_from(line).ok());
    let lines = lines_of(&content);
    let line = line.filter(|line| (1..=lines.len()).contains(line)).ok_or(RejectionReason::LineNotFound)?;
    if !finding.needs_quote {
        return Ok((file, Some(line))); // Scanners and partners read the code by themselves.
    }
    let quote = finding.fields["quote"].as_str().unwrap_or_default();
    let found = line_of_quote(&lines, line, quote).ok_or(RejectionReason::QuoteNotFound)?;
    Ok((file, Some(found)))
}

/// The lines as an agent's tools count them. A lone carriage return does not start a new one.
fn lines_of(content: &[u8]) -> Vec<&[u8]> {
    content.split_inclusive(|byte| *byte == b'\n').collect()
}

fn comparable(text: &str, ascii_only: bool) -> String {
    text.chars().filter(|letter| !letter.is_whitespace() && (letter.is_ascii() || !ascii_only)).collect()
}

/// The line, close to the one given, that really holds the quoted code, or None.
///
/// Agents copy code well and count lines badly, so the quote is the proof and the number is a hint.
fn line_of_quote(lines: &[&[u8]], line: usize, quote: &str) -> Option<usize> {
    let texts: Vec<Cow<str>> = lines.iter().map(|line| String::from_utf8_lossy(line)).collect();
    // Old systems use other encodings, and each tool shows their accents in its own way.
    let ascii_only = texts.iter().any(|text| text.contains('\u{fffd}'));
    let wanted = comparable(quote.trim().split(LINE_ENDS).next()?, ascii_only);
    if wanted.is_empty() {
        return None;
    }
    let nearby = line.saturating_sub(NEARBY_LINES).max(1)..=(line + NEARBY_LINES).min(lines.len());
    nearby
        .filter(|number| comparable(&texts[number - 1], ascii_only).contains(&wanted))
        .min_by_key(|number| number.abs_diff(line))
}

/// The finding ready for the report, or the reason to reject it.
pub fn check(finding: &RawFinding, root: &Path, project_files: &BTreeSet<String>) -> Result<Finding, RejectionReason> {
    let fields = finding.fields.as_object().ok_or(RejectionReason::NotAnObject)?;
    let value = |name: &str| fields.get(name).unwrap_or(&Value::Null);
    let text = |name: &str| value(name).as_str();
    let explanation = |name: &str| text(name).filter(|text| !text.trim().is_empty());

    let pillar = Pillar::from_value(value("pillar")).ok_or(RejectionReason::UnknownPillar)?;
    let severity = Severity::from_value(value("severity")).ok_or(RejectionReason::UnknownSeverity)?;
    let title = explanation("title").ok_or(RejectionReason::NoExplanation)?;
    let reason = explanation("reason").ok_or(RejectionReason::NoExplanation)?;
    let (file, line) = validate_place(finding, root, project_files)?;
    Ok(Finding {
        id: String::new(),
        pillar,
        severity: severity.limited_by(pillar),
        file,
        line,
        title: mask(title),
        reason: mask(reason),
        scenario: text("scenario").map(mask),
        fix: text("fix").map(mask),
        cwe: text("cwe").filter(|cwe| CWE.is_match(cwe)).map(str::to_owned),
        package: None,
        sources: BTreeSet::from([finding.source.clone()]),
        verdict: None,
        verdict_reason: None,
    })
}
