//! Describes a project without a model: languages, size and key files.

use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::env;
use std::fs;
use std::path::Path;
use std::sync::LazyLock;

use indexmap::IndexMap;
use regex::Regex;

use crate::contracts::{Feature, FeatureKind, Inventory, LanguageTotals, SkipReason, Skipped, Source, Summary};
use crate::errors::{AuditError, Result};
use crate::git::{current_commit, find_repository, output_of};
use crate::languages::{FIRST_BYTES, language_of};
use crate::masking::mask;
use crate::paths::{resolve, text};
use crate::tools::tool_status;

const MAX_FILES: usize = 20_000;
const MAX_FILE_BYTES: u64 = 1024 * 1024;
const MAX_FEATURE_EXAMPLES: usize = 10;

#[rustfmt::skip]
const THIRD_PARTY_FOLDERS: [&str; 17] = [
    "node_modules", "bower_components", "vendor", "third_party", ".venv", "venv", "site-packages", "Pods", "dist",
    "__pycache__", ".git", ".next", ".nuxt", ".svelte-kit", ".gradle", ".terraform", ".cache",
];
/// Folders that are often the project's own source when they are versioned, such as Go's `build` or a CLI's `bin`.
const AMBIGUOUS_FOLDERS: [&str; 6] = ["build", "target", "out", "bin", "obj", "coverage"];

#[rustfmt::skip]
const RECENT_HISTORY: [&str; 11] = [
    "log", "--since=1.year", "--max-count=2000", "--no-merges", "--no-show-signature", "--no-ext-diff", "--no-renames",
    "--name-only", "--relative", "-z", "--format=",
];

static GENERATED: LazyLock<Regex> = LazyLock::new(|| {
    pattern(r"(\.min\.(js|css)|\.bundle\.js|\.map|\.pb\.go|_pb2\.py|\.g\.dart|\.designer\.cs|\.snap)$")
});

/// Each pattern is searched in the path relative to the project.
static FEATURES: LazyLock<Vec<(FeatureKind, Regex)>> = LazyLock::new(|| {
    [
        (
            FeatureKind::Manifests,
            r"(^|/)(package\.json|composer\.json|pyproject\.toml|requirements[\w.-]*\.txt|Pipfile|go\.mod|Cargo\.toml|pom\.xml|build\.gradle(\.kts)?|Gemfile|mix\.exs|pubspec\.yaml|Package\.swift|[^/]+\.(cs|fs|vb)proj)$",
        ),
        (
            FeatureKind::Lockfiles,
            r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|composer\.lock|poetry\.lock|uv\.lock|Pipfile\.lock|go\.sum|Cargo\.lock|Gemfile\.lock|mix\.lock|pubspec\.lock|packages\.lock\.json)$",
        ),
        (
            FeatureKind::Tests,
            r"(^|/)(tests?|specs?|__tests__|testes|pruebas|e2e)/|(^|/)test_[^/]+$|[._-](test|spec)\.[^/]+$|(?-i:Tests?\.\w+$)",
        ),
        (
            FeatureKind::Ci,
            r"^(\.github/workflows/|\.gitlab-ci\.yml$|bitbucket-pipelines\.yml$|\.circleci/|Jenkinsfile$|azure-pipelines|\.travis\.yml$|\.woodpecker|\.forgejo/workflows/|\.gitea/workflows/)",
        ),
        (FeatureKind::Containers, r"(^|/)((Docker|Container)file[^/]*|(docker-)?compose[\w.-]*\.ya?ml)$"),
        (FeatureKind::Infrastructure, r"\.tf$|(^|/)(helm|charts|k8s|kubernetes|ansible)/"),
        (
            FeatureKind::StyleConfig,
            r"(^|/)(\.editorconfig|\.prettierrc[^/]*|prettier\.config[^/]*|\.?eslint[^/]*|biome\.jsonc?|pint\.json|\.php-cs-fixer[^/]*|phpstan[^/]*|ruff\.toml|\.flake8|\.pylintrc|\.golangci[^/]*|rustfmt\.toml|\.rubocop\.yml|\.clang-format|\.pre-commit-config\.yaml)$",
        ),
        (FeatureKind::Documentation, r"(^|/)(README|CONTRIBUTING|SECURITY|ARCHITECTURE|CHANGELOG)[^/]*$"),
        (FeatureKind::Decisions, r"(^|/)(adrs?|rfcs?|decisions|decisoes)/[^/]+$"),
        // Lists of what the scanners must not report, written by the project under audit.
        (FeatureKind::ScannerExclusions, r"(^|/)\.(gitleaks|semgrep)ignore$"),
        // Instructions for coding agents, which must not steer the audit.
        (
            FeatureKind::AgentInstructions,
            r"(^|/)(CLAUDE(\.local)?\.md|AGENTS\.md|GEMINI\.md|\.cursorrules|copilot-instructions\.md)$|(^|/)\.(claude|cursor)/",
        ),
    ]
    .map(|(kind, text)| (kind, pattern(text)))
    .into()
});

/// What cannot be printed, and the marks that could close the code around a name or open a comment.
static UNSAFE: LazyLock<Regex> = LazyLock::new(|| pattern(r"[`<>\u{FFFD}]|[[\p{C}\p{Z}]--[ ]]"));

/// English, Portuguese and Spanish words for the places where a mistake costs the most.
static SENSITIVE: LazyLock<Regex> = LazyLock::new(|| {
    pattern(
        r"auth|login|session|sess[ai]o|sesion|password|senha|token|crypt|permission|permiss|polic(y|ies)|admin|user|usuario|pay|pagamento|pago|billing|invoice|fatura|factura|order|pedido|upload|webhook|route|rota|ruta|controller|handler|middleware|api|query|repositor|migrat|config|settings",
    )
});

fn pattern(text: &str) -> Regex {
    Regex::new(&format!("(?i){text}")).expect("valid pattern")
}

/// Relative paths of the project's files. Git's own list respects .gitignore.
///
/// A name that is not UTF-8 gets a replacement mark, which makes it unsafe.
fn list_files(folder: &Path, repository: Option<&Path>) -> Result<Vec<String>> {
    if repository.is_none() {
        return Ok(walk(folder));
    }
    let listing = output_of(folder, &["ls-files", "-z", "--cached", "--others", "--exclude-standard"])?;
    Ok(names_in(&listing).collect::<BTreeSet<_>>().into_iter().map(decode).collect())
}

/// The names in the output of a Git command with `-z`.
fn names_in(listing: &[u8]) -> impl Iterator<Item = &[u8]> {
    listing.split(|byte| *byte == 0).filter(|name| !name.is_empty())
}

fn decode(name: &[u8]) -> String {
    String::from_utf8_lossy(name).into_owned()
}

/// The files of a folder without Git. A folder that cannot be opened is left out, and no link is followed.
fn walk(root: &Path) -> Vec<String> {
    let mut files = Vec::new();
    let mut pending = vec![root.to_path_buf()];
    while let Some(folder) = pending.pop() {
        for entry in fs::read_dir(folder).into_iter().flatten().flatten() {
            let path = entry.path();
            if entry.file_type().is_ok_and(|kind| kind.is_dir()) {
                if !is_third_party(&entry.file_name().to_string_lossy(), false) {
                    pending.push(path);
                }
            } else if !path.is_dir() {
                files.extend(path.strip_prefix(root).map(text));
            }
        }
        if files.len() > MAX_FILES {
            break;
        }
    }
    files.sort_unstable();
    files
}

fn is_third_party(folder: &str, versioned: bool) -> bool {
    THIRD_PARTY_FOLDERS.contains(&folder) || (!versioned && AMBIGUOUS_FOLDERS.contains(&folder))
}

/// Whether a name could pass for an instruction or a secret, or cannot be written in an assignment.
fn is_unsafe_name(relative: &str) -> bool {
    UNSAFE.is_match(relative) || mask(relative) != relative
}

fn reason_in_the_name(relative: &str, versioned: bool) -> Option<SkipReason> {
    let folders = relative.rsplit_once('/').map_or("", |(folders, _)| folders);
    if is_unsafe_name(relative) {
        Some(SkipReason::UnsafeName)
    } else if folders.split('/').any(|folder| is_third_party(folder, versioned)) {
        Some(SkipReason::ThirdParty)
    } else {
        GENERATED.is_match(relative).then_some(SkipReason::Generated)
    }
}

fn reason_to_skip(folder: &Path, relative: &str, versioned: bool) -> Option<SkipReason> {
    let by_name = reason_in_the_name(relative, versioned);
    if by_name.is_some() {
        return by_name;
    }
    let path = folder.join(relative);
    if path.is_symlink() || !resolve(&path).is_ok_and(|real| real.starts_with(folder)) {
        return Some(SkipReason::Link);
    }
    match path.metadata() {
        Ok(details) if details.is_file() => (details.len() > MAX_FILE_BYTES).then_some(SkipReason::TooLarge),
        _ => Some(SkipReason::Missing),
    }
}

fn count_lines(content: &[u8]) -> usize {
    content.split_inclusive(|byte| *byte == b'\n').count()
}

/// How many recent commits touched each file.
fn count_changes(folder: &Path) -> HashMap<String, usize> {
    let mut changes = HashMap::new();
    // A partial copy lacks old objects. The inventory then declares that there is no history.
    for name in names_in(&output_of(folder, &RECENT_HISTORY).unwrap_or_default()) {
        *changes.entry(decode(name.trim_ascii_start())).or_default() += 1;
    }
    changes
}

fn is_shallow(folder: &Path) -> Result<bool> {
    Ok(output_of(folder, &["rev-parse", "--is-shallow-repository"])?.trim_ascii() == b"true")
}

fn features_of(files: &[&str]) -> BTreeMap<FeatureKind, Feature> {
    let describe = |found: &Regex| {
        let matches: Vec<_> = files.iter().filter(|path| found.is_match(path)).collect();
        let examples = matches.iter().take(MAX_FEATURE_EXAMPLES).map(ToString::to_string).collect();
        Feature { count: matches.len(), examples }
    };
    FEATURES.iter().map(|(kind, found)| (*kind, describe(found))).collect()
}

pub fn is_test(path: &str) -> bool {
    FEATURES.iter().any(|(kind, found)| *kind == FeatureKind::Tests && found.is_match(path))
}

/// Describe a source file, or return None when it is not code. A file that cannot be read gives the reason.
fn read_source(
    folder: &Path,
    relative: &str,
    changes: &HashMap<String, usize>,
) -> std::result::Result<Option<Source>, SkipReason> {
    let content = fs::read(folder.join(relative)).map_err(|_| SkipReason::Unreadable)?;
    let start = &content[..content.len().min(FIRST_BYTES)];
    let Some(language) = language_of(relative, start).filter(|_| !content.is_empty()) else { return Ok(None) };
    if start.contains(&0) {
        // An image or an archive is not a program that could not be read.
        return if language.starts_with("Other") { Ok(None) } else { Err(SkipReason::Binary) };
    }
    Ok(Some(Source {
        path: relative.to_owned(),
        language,
        lines: count_lines(&content),
        changes: changes.get(relative).copied().unwrap_or_default(),
        sensitive: SENSITIVE.is_match(relative),
    }))
}

/// The files of a project, sorted by what the audit does with each one.
#[derive(Default)]
struct Sorted {
    own: BTreeSet<String>,
    sources: Vec<Source>,
    skipped: Skipped,
    features: BTreeMap<FeatureKind, Feature>,
}

fn sort_files(folder: &Path, files: &[String], versioned: bool, changes: &HashMap<String, usize>) -> Sorted {
    let mut sorted = Sorted::default();
    let (mut described, mut unread) = (Vec::new(), Vec::new());
    for relative in files {
        let reason = reason_to_skip(folder, relative, versioned);
        if matches!(reason, None | Some(SkipReason::TooLarge)) {
            described.push(relative.as_str());
        }
        if let Some(reason) = reason {
            *sorted.skipped.entry(reason).or_default() += 1;
            continue;
        }
        sorted.own.insert(relative.clone());
        match read_source(folder, relative, changes) {
            Ok(source) => sorted.sources.extend(source),
            Err(reason) => unread.push(reason),
        }
    }
    for reason in unread {
        *sorted.skipped.entry(reason).or_default() += 1;
    }
    sorted.features = features_of(&described);
    sorted
}

/// The languages, from the one with most lines to the one with fewest.
fn summarize_languages(sources: &[Source]) -> IndexMap<String, LanguageTotals> {
    let mut languages: IndexMap<String, LanguageTotals> = IndexMap::new();
    for source in sources {
        let totals = languages.entry(source.language.clone()).or_default();
        totals.files += 1;
        totals.lines += source.lines;
    }
    languages.sort_by(|_, first, _, second| second.lines.cmp(&first.lines));
    languages
}

/// The name of this system, as in the instructions to install each scanner.
fn system() -> &'static str {
    match env::consts::OS {
        "linux" => "Linux",
        "macos" => "Darwin",
        other => other,
    }
}

/// Describe the project in `folder`, which must be a real path.
pub fn inspect(folder: &Path) -> Result<Inventory> {
    let repository = find_repository(folder)?;
    let versioned = repository.is_some();
    let all_files = list_files(folder, repository.as_deref())?;
    let files = &all_files[..all_files.len().min(MAX_FILES)];
    let commit = if versioned { current_commit(folder)? } else { None };
    let changes = if commit.is_some() { count_changes(folder) } else { HashMap::new() };
    let Sorted { own, sources, skipped, features } = sort_files(folder, files, versioned, &changes);
    if sources.is_empty() {
        return Err(AuditError::new("no_source_code", "No source code was found in this folder."));
    }
    let summary = Summary {
        path: text(folder),
        commit,
        versioned,
        // A shallow copy has one commit, so its change counts say nothing.
        has_history: !changes.is_empty() && !is_shallow(folder)?,
        system: system().to_owned(),
        files: files.len(),
        truncated: all_files.len() > MAX_FILES,
        skipped,
        source_files: sources.len(),
        source_lines: sources.iter().map(|source| source.lines).sum(),
        languages: summarize_languages(&sources),
        tools: tool_status(system()),
    };
    Ok(Inventory { summary, features, sources, project_files: own })
}
