//! Reads each findings format and returns findings with the same fields.

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

use regex::Regex;
use serde::Deserialize;
use serde::de::DeserializeOwned;
use serde_json::{Map, Value, json};

use crate::errors::{AuditError, Result};
use crate::severity::Severity;

static CWE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)CWE-0*(\d+)").expect("valid pattern"));

/// A finding as a model or a tool gave it. Nothing in `fields` is trusted before it is checked.
pub struct RawFinding {
    pub fields: Value,
    pub source: String,
    /// Whether it belongs to a file as a whole, so that no line is expected.
    pub whole_file: bool,
    /// Whether it must quote the code as a proof.
    pub needs_quote: bool,
}

pub fn load(path: &Path) -> Result<Vec<RawFinding>> {
    let name = path.file_name().unwrap_or_default().to_string_lossy();
    let extension = path.extension().unwrap_or_default().to_string_lossy().to_lowercase();
    let loader = match extension.as_str() {
        "json" => load_auditor,
        "jsonl" => load_claude_security,
        "sarif" => load_sarif,
        _ => return Err(AuditError::new("unknown_format", format!("{name}: expected .json, .jsonl or .sarif."))),
    };
    let text =
        fs::read_to_string(path).map_err(|error| AuditError::new("unreadable_findings", format!("{name}: {error}")))?;
    loader(&text, &name)
}

fn read_json<T: DeserializeOwned>(text: &str, name: &str) -> Result<T> {
    serde_json::from_str(text)
        .map_err(|error| AuditError::new("invalid_findings", format!("{name} is not in the expected format: {error}.")))
}

fn load_auditor(text: &str, name: &str) -> Result<Vec<RawFinding>> {
    #[derive(Deserialize)]
    struct Answer {
        findings: Vec<Value>,
    }
    let source = format!("auditor-{}", name.split('.').next().unwrap_or_default());
    let answer: Answer = read_json(text, name)?;
    // An auditor always read the code, so it cannot skip the check of the line.
    let proven = |fields| RawFinding { fields, source: source.clone(), whole_file: false, needs_quote: true };
    Ok(answer.findings.into_iter().map(proven).collect())
}

fn load_claude_security(text: &str, name: &str) -> Result<Vec<RawFinding>> {
    let mut findings = Vec::new();
    for line in text.lines().filter(|line| !line.trim().is_empty()) {
        let item: Map<String, Value> = read_json(line, name)?;
        let field = |name: &str| item.get(name).cloned().unwrap_or_default();
        let fields = json!({
            "pillar": "security",
            "severity": field("severity").as_str().unwrap_or_default().to_lowercase(),
            "file": field("file"),
            "line": field("line"),
            "title": field("title"),
            "reason": field("description"),
            "scenario": field("exploit_scenario"),
            "fix": field("recommendation"),
            "cwe": field("cwe_id"),
        });
        findings.push(RawFinding {
            fields,
            source: "claude-security".to_owned(),
            whole_file: false,
            needs_quote: false,
        });
    }
    Ok(findings)
}

// The parts of SARIF that the scanners use. Each one may be absent or null.

#[derive(Deserialize)]
struct Sarif {
    runs: Option<Vec<Run>>,
}

#[derive(Deserialize)]
struct Run {
    tool: Tool,
    results: Option<Vec<ScanResult>>,
}

#[derive(Deserialize)]
struct Tool {
    driver: Driver,
}

#[derive(Deserialize)]
struct Driver {
    name: String,
    rules: Option<Vec<Rule>>,
}

#[derive(Default, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Rule {
    id: String,
    short_description: Option<Message>,
    default_configuration: Option<Configuration>,
    properties: Option<Map<String, Value>>,
}

#[derive(Deserialize)]
struct Configuration {
    level: Option<String>,
}

#[derive(Deserialize)]
struct Message {
    text: Option<String>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct ScanResult {
    rule_id: Option<String>,
    level: Option<String>,
    message: Option<Message>,
    locations: Option<Vec<Location>>,
    suppressions: Option<Vec<Value>>,
    properties: Option<Map<String, Value>>,
}

#[derive(Default, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Location {
    physical_location: Option<PhysicalLocation>,
}

#[derive(Default, Deserialize)]
#[serde(rename_all = "camelCase")]
struct PhysicalLocation {
    artifact_location: Option<Artifact>,
    region: Option<Region>,
}

#[derive(Deserialize)]
struct Artifact {
    uri: Option<String>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Region {
    start_line: Option<Value>,
}

fn load_sarif(text: &str, name: &str) -> Result<Vec<RawFinding>> {
    let sarif: Sarif = read_json(text, name)?;
    let mut findings = Vec::new();
    for run in sarif.runs.unwrap_or_default() {
        let tool = run.tool.driver.name.to_lowercase();
        let rules = run.tool.driver.rules.unwrap_or_default();
        let without_rule = Rule::default();
        for result in run.results.unwrap_or_default() {
            if result.suppressions.as_ref().is_some_and(|given| !given.is_empty()) {
                continue;
            }
            // The last one wins when a tool repeats an identifier.
            let rule = rules.iter().rev().find(|rule| Some(&rule.id) == result.rule_id.as_ref());
            findings.push(sarif_finding(result, rule.unwrap_or(&without_rule), &tool));
        }
    }
    Ok(findings)
}

fn sarif_finding(result: ScanResult, rule: &Rule, tool: &str) -> RawFinding {
    let (finds_secrets, is_semgrep) = (tool.contains("gitleaks"), tool.contains("semgrep"));
    let severity = sarif_severity(&result, rule, if finds_secrets { Severity::High } else { Severity::Medium });
    let id = result.rule_id.unwrap_or_default();
    let described = rule.short_description.as_ref().and_then(|description| description.text.clone());
    let title = if is_semgrep {
        id.rsplit('.').next().unwrap_or_default().to_owned() // Its descriptions only repeat the whole id.
    } else {
        described.filter(|text| !text.is_empty()).unwrap_or(id)
    };
    let message = result.message.and_then(|message| message.text);
    let place = result.locations.unwrap_or_default().into_iter().next().unwrap_or_default();
    let place = place.physical_location.unwrap_or_default();
    let uri = place.artifact_location.and_then(|artifact| artifact.uri).filter(|uri| !uri.is_empty());
    let line = place.region.and_then(|region| region.start_line);
    let fields = json!({
        "pillar": "security",
        "severity": severity,
        "file": uri.map(|uri| sarif_path(&uri, finds_secrets || is_semgrep)),
        "line": line,
        "title": title,
        // The message of a secret scanner may quote the secret.
        "reason": if finds_secrets { Some(title.clone()) } else { message },
        "cwe": if finds_secrets { Some("CWE-798".to_owned()) } else { sarif_cwe(rule) },
    });
    RawFinding { fields, source: tool.to_owned(), whole_file: line.is_none(), needs_quote: false }
}

fn sarif_severity(result: &ScanResult, rule: &Rule, default: Severity) -> Severity {
    let score = |properties: &Option<Map<String, Value>>| properties.as_ref()?.get("security-severity").cloned();
    let score = score(&result.properties).or_else(|| score(&rule.properties));
    let number = score.and_then(|score| score.as_f64().or_else(|| score.as_str()?.trim().parse().ok()));
    if let Some(number) = number {
        let levels = [(9.0, Severity::Critical), (7.0, Severity::High), (4.0, Severity::Medium)];
        return levels.into_iter().find(|(minimum, _)| number >= *minimum).map_or(Severity::Low, |(_, level)| level);
    }
    let usual = rule.default_configuration.as_ref().and_then(|configuration| configuration.level.as_deref());
    match result.level.as_deref().filter(|level| !level.is_empty()).or(usual) {
        Some("error") => Severity::High,
        Some("warning") => Severity::Medium,
        Some("note" | "none") => Severity::Low,
        _ => default,
    }
}

/// The path in a finding. Gitleaks and Semgrep write it as it is, so `a%41.py` must not become `aA.py`.
fn sarif_path(uri: &str, is_plain: bool) -> String {
    if let Some(rest) = uri.strip_prefix("file://") {
        let path = &rest[rest.find('/').unwrap_or(rest.len())..];
        return percent_decoded(&path[..path.find(['?', '#']).unwrap_or(path.len())]);
    }
    if is_plain { uri.to_owned() } else { percent_decoded(uri) }
}

fn percent_decoded(text: &str) -> String {
    let (bytes, mut decoded, mut position) = (text.as_bytes(), Vec::with_capacity(text.len()), 0);
    while let Some(byte) = bytes.get(position) {
        let hexadecimal =
            text.get(position + 1..position + 3).filter(|pair| pair.bytes().all(|one| one.is_ascii_hexdigit()));
        match hexadecimal.and_then(|pair| u8::from_str_radix(pair, 16).ok()) {
            Some(value) if *byte == b'%' => {
                decoded.push(value);
                position += 3;
            }
            _ => {
                decoded.push(*byte);
                position += 1;
            }
        }
    }
    String::from_utf8_lossy(&decoded).into_owned()
}

fn sarif_cwe(rule: &Rule) -> Option<String> {
    let properties = serde_json::to_string(rule.properties.as_ref()?).ok()?;
    Some(format!("CWE-{}", &CWE.captures(&properties)?[1]))
}

/// The files in `folder` with this extension, in order.
pub fn files_in(folder: &Path, extension: &str) -> Result<Vec<PathBuf>> {
    let entries = fs::read_dir(folder).map_err(AuditError::on(folder))?;
    let mut paths = Vec::new();
    for entry in entries {
        paths.push(entry.map_err(AuditError::on(folder))?.path());
    }
    paths.retain(|path| path.extension().is_some_and(|found| found == extension));
    paths.sort_unstable();
    Ok(paths)
}
