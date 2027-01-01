//! The shape of the data that one step hands to the next.

use std::collections::{BTreeMap, BTreeSet};

use clap::ValueEnum;
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};

use crate::groups::{Level, Pillar};
use crate::severity::Severity;
use crate::tools::{Scanner, ToolStatus};

/// The name of a value as it is written in JSON, to show it in a text.
pub fn name_of(value: &impl Serialize) -> String {
    serde_json::to_value(value).ok().and_then(|value| value.as_str().map(str::to_owned)).unwrap_or_default()
}

/// What changes from one coding agent to another.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Adapter {
    /// Counts on the hooks and the agents of our plugin.
    ClaudeCode,
    /// Counts only on an agent that reads files and runs commands.
    Any,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, ValueEnum)]
#[serde(rename_all = "lowercase")]
pub enum Depth {
    Quick,
    Standard,
    Deep,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Verdict {
    Confirmed,
    Refuted,
    Uncertain,
    /// Nobody checked it. The verifier cannot answer this.
    NotVerified,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Finding {
    pub id: String,
    pub pillar: Pillar,
    pub severity: Severity,
    pub file: String,
    /// None when the finding belongs to the whole file, such as a vulnerable package.
    pub line: Option<usize>,
    pub title: String,
    pub reason: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub scenario: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub fix: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub cwe: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub package: Option<String>,
    pub sources: BTreeSet<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub verdict: Option<Verdict>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub verdict_reason: Option<String>,
}

/// Two findings, by their identifiers, that may be one defect.
pub type Pair = [String; 2];
pub type Totals = BTreeMap<Severity, usize>;

/// Why a finding has no valid evidence. It is reported apart, never dropped in silence.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RejectionReason {
    NotAnObject,
    UnknownPillar,
    UnknownSeverity,
    NoExplanation,
    FileNotFound,
    NotAProjectFile,
    LineNotFound,
    QuoteNotFound,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Rejection {
    pub source: String,
    pub position: usize,
    pub reason: RejectionReason,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct Merged {
    pub totals: Totals,
    pub findings: Vec<Finding>,
    pub possible_duplicates: Vec<Pair>,
    pub rejected: Vec<Rejection>,
}

/// A strength or a doubt about one file.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Note {
    pub file: String,
    pub text: String,
}

/// The state of a pillar, from the least to the most serious, so that the worst opinion wins.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Rating {
    NotAssessed,
    Meets,
    PartlyMeets,
    Fails,
}

pub type Ratings = BTreeMap<Pillar, Rating>;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Source {
    pub path: String,
    pub language: String,
    pub lines: usize,
    /// How many recent commits touched it.
    pub changes: usize,
    /// Whether its name suggests a place where a mistake costs more.
    pub sensitive: bool,
}

/// What a project may have, recognized by the names of its files.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum FeatureKind {
    Manifests,
    Lockfiles,
    Tests,
    Ci,
    Containers,
    Infrastructure,
    StyleConfig,
    Documentation,
    Decisions,
    ScannerExclusions,
    AgentInstructions,
}

#[derive(Debug, Default, Serialize, Deserialize)]
pub struct Feature {
    pub count: usize,
    pub examples: Vec<String>,
}

/// Why a file of the folder was not read.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SkipReason {
    UnsafeName,
    ThirdParty,
    Generated,
    Link,
    Missing,
    TooLarge,
    Unreadable,
    Binary,
}

pub type Skipped = IndexMap<SkipReason, usize>;

#[derive(Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct LanguageTotals {
    pub files: usize,
    pub lines: usize,
}

/// What the session sees of a project.
#[derive(Debug, Serialize, Deserialize)]
pub struct Summary {
    pub path: String,
    pub commit: Option<String>,
    pub versioned: bool,
    pub has_history: bool,
    pub system: String,
    pub files: usize,
    pub truncated: bool,
    pub skipped: Skipped,
    pub source_files: usize,
    pub source_lines: usize,
    pub languages: IndexMap<String, LanguageTotals>,
    pub tools: Vec<ToolStatus>,
}

/// The summary and the lists that are too long to show.
#[derive(Debug, Serialize, Deserialize)]
pub struct Inventory {
    #[serde(flatten)]
    pub summary: Summary,
    pub features: BTreeMap<FeatureKind, Feature>,
    pub sources: Vec<Source>,
    pub project_files: BTreeSet<String>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct State {
    pub project: String,
    pub report_root: String,
    pub report_name: Option<String>,
    pub adapter: Adapter,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ScanStatus {
    Done,
    NothingToScan,
    NotInstalled,
    Timeout,
    Failed,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ScannerResult {
    pub name: Scanner,
    pub status: ScanStatus,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub exit_code: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub message: Option<String>,
}

/// Whether something kept the agents inside the project, or they were only asked to stay in it.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ReadingLimits {
    Enforced,
    OnlyRequested,
}

/// What the audit covers, as known when it is planned.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Coverage {
    pub depth: Depth,
    pub source_files: usize,
    pub files_planned: usize,
    pub files_with_secrets_not_read: BTreeSet<String>,
    pub scanners: Vec<ScannerResult>,
    pub reading_limits: ReadingLimits,
    pub excluded_by_the_project: Vec<String>,
    pub left_out: Skipped,
    pub too_many_files: bool,
}

/// What the audit really covered.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FinalCoverage {
    #[serde(flatten)]
    pub planned: Coverage,
    /// None when nothing recorded the reading.
    pub files_read: Option<usize>,
    pub missing_answers: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Assignment {
    pub name: String,
    pub file: String,
    /// For the agents that know the names of our models.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub model: Option<String>,
    /// For the other agents, which choose the model.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub level: Option<Level>,
    pub pillars: Vec<Pillar>,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct Plan {
    pub assignments: Vec<Assignment>,
    pub files_planned: usize,
    pub coverage: Coverage,
}

/// Everything that the report needs.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Outcome {
    pub commit: Option<String>,
    pub totals: Totals,
    pub findings: Vec<Finding>,
    pub refuted: usize,
    pub rejected: usize,
    pub pillars: Ratings,
    pub strengths: Vec<Note>,
    pub set_aside: Vec<Note>,
    pub coverage: FinalCoverage,
    pub write_report_to: String,
}
