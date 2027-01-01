//! Decides what each auditor reads, so that no auditor spends tokens looking for files.

use std::cmp::Reverse;
use std::collections::BTreeSet;
use std::fmt::Write;
use std::path::{Path, PathBuf};

use indexmap::IndexSet;
use serde::Serialize;
use serde_json::Serializer;
use serde_json::ser::PrettyFormatter;

use crate::adapters::read_page;
use crate::answers::{VERIFIER, place_of};
use crate::contracts::{Adapter, Assignment, Depth, FeatureKind, Finding, Inventory, Pair, Source};
use crate::errors::{AuditError, Result};
use crate::groups::{Group, Level};
use crate::guidance::command;
use crate::inventory::is_test;
use crate::paths::text;
use crate::workspace::{self, ASSIGNMENTS};

/// A file longer than this is searched, and only the parts that matter are read.
const LONG_FILE_LINES: usize = 1000;
const QUICK_SAMPLE: usize = 5;
#[rustfmt::skip]
const OLDER_LANGUAGES: [&str; 12] = [
    "ABAP", "Ada", "COBOL", "Fortran", "Informix 4GL", "JCL", "Pascal", "PL/I", "Progress", "REXX", "RPG", "xBase",
];
const CONFIDENCE_FEATURES: [FeatureKind; 5] = [
    FeatureKind::Manifests,
    FeatureKind::Ci,
    FeatureKind::Documentation,
    FeatureKind::Decisions,
    FeatureKind::StyleConfig,
];

/// How much one auditor reads, and how many auditors a group may have.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Limits {
    pub files: usize,
    pub lines: usize,
    pub batches: usize,
}

impl Limits {
    fn of(depth: Depth) -> Self {
        match depth {
            Depth::Quick => Self { files: 15, lines: 2500, batches: 1 },
            Depth::Standard => Self { files: 25, lines: 4000, batches: 1 },
            Depth::Deep => Self { files: 25, lines: 4000, batches: 4 },
        }
    }

    /// The same number of lines in more and shorter assignments, for a model with little context.
    fn in_small_parts(self) -> Self {
        let lines = 1000;
        Self { files: 8, lines, batches: (self.batches * self.lines).div_ceil(lines) }
    }
}

#[derive(Debug, Clone)]
pub struct Options {
    pub depth: Depth,
    /// The groups that the person asked for. Empty means all of them.
    pub only: Vec<Group>,
    pub partner_does_security: bool,
    /// Files that no auditor may read.
    pub excluded: BTreeSet<String>,
    pub adapter: Adapter,
    pub small: bool,
}

/// A file in the list of an assignment.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ListedFile {
    pub path: String,
    pub lines: usize,
}

impl From<&Source> for ListedFile {
    fn from(source: &Source) -> Self {
        Self { path: source.path.clone(), lines: source.lines }
    }
}

impl ListedFile {
    fn describe(&self) -> String {
        if self.lines > LONG_FILE_LINES {
            return format!("- {} ({} lines: search it, then read only the parts that matter)", self.path, self.lines);
        }
        format!("- {}", self.path)
    }
}

fn busiest_first(source: &Source) -> (Reverse<usize>, &str) {
    (Reverse((source.changes + 1) * source.lines), &source.path)
}

/// Every file the group could read, in the order of importance.
pub fn files_for(group: Group, inventory: &Inventory, excluded: &BTreeSet<String>) -> Vec<ListedFile> {
    let wants_tests = group == Group::Confidence;
    let is_wanted = |source: &&Source| !excluded.contains(&source.path) && is_test(&source.path) == wants_tests;
    let mut sources: Vec<_> = inventory.sources.iter().filter(is_wanted).collect();
    // These groups look for costly mistakes; the others look at how the code is built.
    if matches!(group, Group::Security | Group::Robustness) {
        sources.sort_by_key(|source| (!source.sensitive, busiest_first(source)));
    } else {
        sources.sort_by_key(|source| busiest_first(source));
    }
    let described = if wants_tests { feature_examples(inventory) } else { IndexSet::new() };
    described
        .into_iter()
        .filter(|path| !excluded.contains(*path))
        .map(|path| ListedFile { path: path.to_owned(), lines: 0 })
        .chain(sources.into_iter().map(ListedFile::from))
        .collect()
}

fn feature_examples(inventory: &Inventory) -> IndexSet<&str> {
    let features = CONFIDENCE_FEATURES.iter().filter_map(|kind| inventory.features.get(kind));
    features.flat_map(|feature| &feature.examples).map(String::as_str).collect()
}

/// What the only auditor of the quick depth reads: the riskiest code and a sample of tests and documents.
fn main_files(groups: &[Group], inventory: &Inventory, excluded: &BTreeSet<String>) -> Vec<ListedFile> {
    let mut files = Vec::new();
    if groups.contains(&Group::Confidence) {
        files.extend(files_for(Group::Confidence, inventory, excluded).into_iter().take(QUICK_SAMPLE));
    }
    files.extend(files_for(Group::Security, inventory, excluded));
    files
}

/// Fill each batch up to the limits. A long file counts only as the part that is worth reading.
pub fn split_batches(files: Vec<ListedFile>, limits: Limits) -> Vec<Vec<ListedFile>> {
    let mut batches = Vec::new();
    let (mut batch, mut lines) = (Vec::new(), 0);
    for file in files {
        let cost = file.lines.min(LONG_FILE_LINES);
        if !batch.is_empty() && (batch.len() == limits.files || lines + cost > limits.lines) {
            batches.push(std::mem::take(&mut batch));
            lines = 0;
            if batches.len() == limits.batches {
                return batches;
            }
        }
        batch.push(file);
        lines += cost;
    }
    if !batch.is_empty() {
        batches.push(batch);
    }
    batches
}

/// How the agent hands its answer over. Hooks take it from the message; the others write a file.
fn delivery(run: &Path, name: &str, adapter: Adapter) -> Result<String> {
    if adapter.has_hooks() {
        return Ok("Answer only with the JSON, with no text around it.".to_owned());
    }
    Ok(format!(
        "1. Write the JSON to `{}`.\n\
         2. Run `{} {name}`.\n\
         3. If it prints `error` or `rejected`, open the project's file again, correct the JSON and repeat. \
         Remove what you cannot prove.\n\
         4. When it prints `saved`, follow its `next`.",
        place_of(run, name).display(),
        command("check", run)?
    ))
}

/// One file with everything an agent needs, so that its prompt is a single line.
fn write_assignment(run: &Path, name: &str, instructions: &str, body: &str, adapter: Adapter) -> Result<PathBuf> {
    let path = run.join(ASSIGNMENTS).join(format!("{name}.md"));
    let content = format!(
        "run: {}\nassignment: {name}\n\n{}\n\n## Deliver\n\n{}\n\n{body}\n",
        run.display(),
        read_page("instructions", instructions)?.trim(),
        delivery(run, name, adapter)?
    );
    workspace::write(&path, &content)?;
    Ok(path)
}

fn reading_list(groups: &[Group], inventory: &Inventory, files: &[ListedFile]) -> Result<String> {
    let has_older = inventory.summary.languages.keys().any(|language| OLDER_LANGUAGES.contains(&language.as_str()));
    let names = groups.iter().map(|group| group.name()).chain(has_older.then_some("legacy"));
    let mut body = "# What to look for\n\n".to_owned();
    for name in names {
        body.extend([read_page("checklists", name)?.trim(), "\n\n"]);
    }
    let listing: Vec<_> = files.iter().map(ListedFile::describe).collect();
    let _ = write!(
        body,
        "# Files, most important first\n\nThe project is in `{}`.\n\n{}",
        inventory.summary.path,
        listing.join("\n")
    );
    Ok(body)
}

/// The verifier's assignment, with the findings it must try to refute.
pub fn write_review(
    run: &Path,
    project: &str,
    findings: &[Finding],
    pairs: &[Pair],
    adapter: Adapter,
) -> Result<PathBuf> {
    #[derive(Serialize)]
    struct Material<'a> {
        findings: &'a [Finding],
        possible_duplicates: &'a [Pair],
    }
    let mut material = Vec::new();
    Material { findings, possible_duplicates: pairs }
        .serialize(&mut Serializer::with_formatter(&mut material, PrettyFormatter::with_indent(b" ")))
        .map_err(|error| AuditError::new("system_error", error.to_string()))?;
    let material = String::from_utf8_lossy(&material);
    let body = format!("# Findings\n\nThe project is in `{project}`.\n\n```json\n{material}\n```");
    write_assignment(run, VERIFIER, "verifier", &body, adapter)
}

/// What one auditor, or several with the same subject, will read.
struct Work {
    name: String,
    groups: Vec<Group>,
    level: Level,
    files: Vec<ListedFile>,
}

/// The assignments, and how many files of the project they cover.
pub struct Assignments {
    pub list: Vec<Assignment>,
    pub files_planned: usize,
}

/// Write one assignment per auditor and return what the session needs to start them.
pub fn make_plan(run: &Path, inventory: &Inventory, options: &Options) -> Result<Assignments> {
    let mut list = Vec::new();
    let mut planned = BTreeSet::new();
    for Work { name, groups, level, files } in divide(inventory, options) {
        let body = reading_list(&groups, inventory, &files)?;
        let path = write_assignment(run, &name, "auditor", &body, options.adapter)?;
        planned.extend(files.into_iter().map(|file| file.path));
        let model = options.adapter.model(level).map(str::to_owned);
        let level = model.is_none().then_some(level);
        let pillars = groups.iter().flat_map(|group| group.pillars()).copied().collect();
        list.push(Assignment { name, file: text(&path), model, level, pillars });
    }
    Ok(Assignments { list, files_planned: planned.len() })
}

/// Divide the files of the project among the auditors.
fn divide(inventory: &Inventory, options: &Options) -> Vec<Work> {
    let all = if options.only.is_empty() { Group::ALL.to_vec() } else { options.only.clone() };
    let is_ours = |group: &Group| !(options.partner_does_security && *group == Group::Security);
    let groups: Vec<_> = all.into_iter().filter(is_ours).collect();
    let usual = Limits::of(options.depth);
    let limits = if options.small { usual.in_small_parts() } else { usual };

    let mut works = Vec::new();
    if options.depth == Depth::Quick && !groups.is_empty() {
        let files = main_files(&groups, inventory, &options.excluded);
        works.extend(in_batches("general", &groups, Level::Medium, files, limits));
    } else {
        for group in &groups {
            let files = files_for(*group, inventory, &options.excluded);
            works.extend(in_batches(group.name(), &[*group], group.level(), files, limits));
        }
    }
    if options.depth == Depth::Deep && groups.contains(&Group::Architecture) {
        let files = files_for(Group::Architecture, inventory, &options.excluded);
        works.push(Work {
            name: "overview".to_owned(),
            groups: vec![Group::Architecture],
            level: Level::Strongest,
            files: files.into_iter().take(limits.files).collect(),
        });
    }
    works
}

fn in_batches(name: &str, groups: &[Group], level: Level, files: Vec<ListedFile>, limits: Limits) -> Vec<Work> {
    let batches = split_batches(files, limits);
    let is_single = batches.len() == 1;
    let named = |number: usize| if is_single { name.to_owned() } else { format!("{name}-{number}") };
    batches
        .into_iter()
        .enumerate()
        .map(|(position, files)| Work { name: named(position + 1), groups: groups.to_vec(), level, files })
        .collect()
}
