//! Saves the report where the audited project's Git never sees it.

use std::fs::{self, Permissions};
use std::io::{self, Write};
use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

use caseless::default_case_fold_str;
use regex::Regex;
use serde::Serialize;

use crate::contracts::Finding;
use crate::errors::{AuditError, Result};
use crate::git::{find_repository, is_ignored};
use crate::markdown::inert;
use crate::masking::mask;
use crate::paths::{existing_folder, resolve, text};

pub const REPORT_NAME: &str = "SCRATCHPAD.md";
const NOTE_FOLDERS: [&str; 9] =
    [".docs", ".notes", ".scratch", ".scratchpad", "notes", "scratch", "docs/private", "docs/local", ".veteran-audit"];
const NEW_FOLDERS: [&str; 2] = [".docs", ".veteran-audit"];
const IGNORE_EVERYTHING: &str = "*\n";
pub const START: &str = "<!-- veteran-audit:start -->";
pub const END: &str = "<!-- veteran-audit:end -->";

static NOT_IN_A_NAME: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"[^A-Za-z0-9._-]+").expect("valid pattern"));

/// The folder that receives the report.
struct Shelf {
    root: PathBuf,
    repository: Option<PathBuf>,
    folder: PathBuf,
    exists: bool,
}

/// Where the report will be, as the session shows it to the person.
#[derive(Debug, Serialize)]
pub struct Place {
    pub root: String,
    pub folder: String,
    pub report: String,
    pub needs_consent: bool,
}

#[derive(Debug, Serialize)]
pub struct Saved {
    pub report: String,
    pub updated: bool,
    /// In a project received from someone else, that text may pass for ours.
    pub has_other_text: bool,
    pub ignored_by_git: bool,
}

/// A link could take the report out of the project, to a place that Git does version.
fn is_real_folder(path: &Path, root: &Path) -> bool {
    let expected = resolve(root).ok().zip(path.strip_prefix(root).ok()).map(|(root, relative)| root.join(relative));
    path.is_dir() && expected.is_some() && resolve(path).ok() == expected
}

fn is_protected(folder: &Path, root: &Path, repository: Option<&Path>) -> Result<bool> {
    if !is_real_folder(folder, root) || has_a_twin(folder)? {
        return Ok(false);
    }
    match repository {
        Some(repository) => is_ignored(repository, &folder.join(REPORT_NAME)),
        None => Ok(ignores_itself(folder)),
    }
}

/// On macOS, `scratchpad.md` is the same file as ours, and Git may version it.
fn has_a_twin(folder: &Path) -> Result<bool> {
    for entry in fs::read_dir(folder).map_err(AuditError::on(folder))? {
        let name = entry.map_err(AuditError::on(folder))?.file_name();
        let name = name.to_string_lossy();
        if name != REPORT_NAME && default_case_fold_str(&name) == default_case_fold_str(REPORT_NAME) {
            return Ok(true);
        }
    }
    Ok(false)
}

fn ignores_itself(folder: &Path) -> bool {
    let rules = fs::read(folder.join(".gitignore")).unwrap_or_default();
    String::from_utf8_lossy(&rules).split_whitespace().any(|rule| rule == "*")
}

fn choose_folder(project: &str) -> Result<Shelf> {
    let target = existing_folder(project)?;
    let repository = find_repository(&target)?;
    let root = repository.clone().unwrap_or(target);
    let mut chosen = None;
    for name in NOTE_FOLDERS {
        if is_protected(&root.join(name), &root, repository.as_deref())? {
            chosen = Some((root.join(name), true));
            break;
        }
    }
    let new = || NEW_FOLDERS.iter().map(|name| root.join(name)).find(|folder| folder.symlink_metadata().is_err());
    let Some((folder, exists)) = chosen.or_else(|| new().map(|folder| (folder, false))) else {
        let names = NEW_FOLDERS.join(" and ");
        return Err(AuditError::new("no_safe_folder", format!("{names} exist, but Git does not ignore them.")));
    };
    Ok(Shelf { root, repository, folder, exists })
}

fn report_path(folder: &Path, name: Option<&str>) -> Result<PathBuf> {
    let Some(name) = name else { return Ok(folder.join(REPORT_NAME)) };
    let safe_name = NOT_IN_A_NAME.replace_all(name, "-");
    let safe_name = safe_name.trim_matches(['-', '.']);
    if safe_name.is_empty() {
        return Err(AuditError::new("invalid_name", "The repository name has no usable characters."));
    }
    Ok(folder.join(safe_name).join(REPORT_NAME))
}

/// Where the report of `target` goes. `name` is the repository's, when it was downloaded.
pub fn place_for(target: &str, name: Option<&str>) -> Result<Place> {
    let shelf = choose_folder(target)?;
    Ok(Place {
        folder: text(shelf.folder.strip_prefix(&shelf.root).unwrap_or(&shelf.folder)),
        report: text(&report_path(&shelf.folder, name)?),
        root: text(&shelf.root),
        needs_consent: !shelf.exists,
    })
}

/// Swap only our section of the file, leaving what the person wrote as it is.
fn replace_section(existing: &str, report: &str) -> Result<String> {
    if report.contains(START) || report.contains(END) {
        return Err(AuditError::new("marker_in_report", "The report must not contain the section markers."));
    }
    let section = format!("{START}\n{}\n{END}", report.trim());
    let (starts, ends) = (existing.matches(START).count(), existing.matches(END).count());
    if (starts, ends) == (0, 0) {
        let gap = if existing.is_empty() {
            ""
        } else if existing.ends_with('\n') {
            "\n"
        } else {
            "\n\n"
        };
        return Ok(format!("{existing}{gap}{section}\n"));
    }
    let around = existing.split_once(START).and_then(|(before, rest)| Some((before, rest.split_once(END)?.1)));
    match around {
        Some((before, after)) if (starts, ends) == (1, 1) => Ok(format!("{before}{section}{after}")),
        _ => Err(AuditError::new(
            "broken_markers",
            format!("The markers in {REPORT_NAME} were changed. Fix them or move the file."),
        )),
    }
}

/// The file's text with its own line endings, or an empty text when it does not exist.
fn read_exactly(path: &Path) -> Result<String> {
    match fs::read(path) {
        Ok(content) => String::from_utf8(content)
            .map_err(|_| AuditError::new("not_utf8", format!("{REPORT_NAME} is not UTF-8, so it was left as it is."))),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(String::new()),
        Err(error) => Err(AuditError::on(path)(error)),
    }
}

/// Write beside the file and swap, so a failure never leaves half a report.
fn write_atomically(path: &Path, content: &str) -> Result<()> {
    let save = || -> io::Result<()> {
        let folder = path.parent().unwrap_or(path);
        let mut temporary = tempfile::Builder::new().prefix(".veteran-audit-").tempfile_in(folder)?;
        temporary.write_all(content.as_bytes())?;
        if let Ok(details) = path.metadata() {
            temporary.as_file().set_permissions(Permissions::from_mode(details.permissions().mode()))?;
        }
        temporary.persist(path)?;
        Ok(())
    };
    save().map_err(AuditError::on(path))
}

/// What locates a finding in the report. A published advisory has no line, only a package.
pub fn place_of(finding: &Finding) -> String {
    match finding.line {
        Some(line) => format!("{}:{line}", finding.file),
        None => finding.package.as_ref().unwrap_or(&finding.file).clone(),
    }
}

/// The report as it will be saved, so that the check for forgotten findings sees the final text.
fn read_report(path: &Path) -> Result<String> {
    let report = fs::read_to_string(path).map_err(|error| AuditError::new("unreadable_report", error.to_string()))?;
    Ok(inert(&mask(&report)))
}

/// A model may forget findings while it writes, and the person would never know.
pub fn require_findings(report_file: &Path, findings: &[Finding]) -> Result<()> {
    let report = read_report(report_file)?;
    let forgotten = findings.iter().filter(|finding| !is_cited(finding, &report));
    let missing: Vec<_> = forgotten.map(|finding| format!("{} ({})", place_of(finding), finding.title)).collect();
    if missing.is_empty() {
        return Ok(());
    }
    Err(AuditError::new(
        "report_incomplete",
        format!(
            "The report does not mention: {}. Add each one, with its place written exactly like that (`file:line`), \
             and repeat this step.",
            missing.join("; ")
        ),
    ))
}

/// Line 2 must not count as mentioned because line 20 is, nor `a.py` because `data.py` is.
pub fn is_cited(finding: &Finding, report: &str) -> bool {
    let place = place_of(finding);
    let in_a_path = |letter: char| letter.is_alphanumeric() || "_./-".contains(letter);
    report.match_indices(&place).any(|(start, _)| {
        !report[..start].ends_with(in_a_path) && !report[start + place.len()..].starts_with(char::is_numeric)
    })
}

/// Put the report in the project. `create` tells that the person allowed a new folder.
pub fn save(target: &str, report_file: &Path, name: Option<&str>, create: bool) -> Result<Saved> {
    let report = read_report(report_file)?;
    let Shelf { root, repository, folder, exists } = choose_folder(target)?;
    let path = report_path(&folder, name)?;
    if !exists {
        create_folder(&folder, create)?;
    }
    let parent = path.parent().unwrap_or(&folder);
    fs::create_dir_all(parent).map_err(AuditError::on(parent))?;
    if path.is_symlink() || !is_real_folder(parent, &root) {
        return Err(AuditError::new("link_in_path", "The report path goes through a link, so nothing was saved."));
    }
    // Checked before writing: a report that Git could see must never reach the disk.
    if let Some(repository) = &repository
        && !is_ignored(repository, &path)?
    {
        return Err(AuditError::new("not_ignored", "Git would version the report, so nothing was saved."));
    }
    let existing = read_exactly(&path)?;
    let content = replace_section(&existing, &report)?;
    write_atomically(&path, &content)?;
    let around = [content.split(START).next(), content.rsplit(END).next()];
    Ok(Saved {
        report: text(&path),
        updated: !existing.is_empty(),
        has_other_text: around.into_iter().flatten().any(|part| !part.trim().is_empty()),
        ignored_by_git: repository.is_some(),
    })
}

fn create_folder(folder: &Path, allowed: bool) -> Result<()> {
    if !allowed {
        let name = folder.file_name().unwrap_or_default().to_string_lossy();
        return Err(AuditError::new(
            "needs_consent",
            format!(
                "Nothing was saved: {name}/ does not exist. If the person already allowed the folder, repeat with \
                 --create. Otherwise ask them first."
            ),
        ));
    }
    fs::create_dir(folder).map_err(AuditError::on(folder))?;
    fs::write(folder.join(".gitignore"), IGNORE_EVERYTHING).map_err(AuditError::on(folder))
}
