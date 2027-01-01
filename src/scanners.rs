//! Runs the optional scanners with our settings, never with those of the audited project.

use std::ffi::{OsStr, OsString};
use std::fs;
use std::io;
use std::path::Path;
use std::process::{Command, Output};
use std::time::Duration;

use crate::adapters::skill_folder;
use crate::contracts::{ScanStatus, ScannerResult};
use crate::errors::{AuditError, Result};
use crate::git::limit_git_of;
use crate::programs::{find_program, run};
use crate::tools::Scanner;

const TIME_LIMIT: Duration = Duration::from_secs(540);
const MAX_MESSAGE: usize = 300;
// The exit codes that OSV-Scanner documents.
const OSV_FOUND_PROBLEMS: i32 = 1;
const OSV_NOTHING_TO_SCAN: i32 = 128;

/// What the scanner receives to read `folder` and write its findings to `output`.
fn arguments_for(scanner: Scanner, folder: &Path, output: &Path, settings: &Path) -> Vec<OsString> {
    let (gitleaks, osv_scanner) = (settings.join("gitleaks.toml"), settings.join("osv-scanner.toml"));
    let (folder, output) = (folder.as_os_str(), output.as_os_str());
    let words = |text: &'static str| text.split(' ').map(OsStr::new).collect::<Vec<_>>();
    // `--no-resolve` and `--offline-scan` keep the project from choosing servers for us to contact.
    let parts = match scanner {
        Scanner::Gitleaks => vec![
            words("dir"),
            vec![folder, OsStr::new("--config"), gitleaks.as_os_str()],
            words("--redact --no-banner --ignore-gitleaks-allow --exit-code 0 --report-format sarif --report-path"),
            vec![output],
        ],
        Scanner::Semgrep => vec![
            words("scan --config p/default --metrics off --disable-version-check --quiet --disable-nosem --sarif"),
            vec![OsStr::new("--output"), output, folder],
        ],
        Scanner::OsvScanner => vec![
            words("scan source --recursive --no-resolve --config"),
            vec![osv_scanner.as_os_str()],
            words("--format sarif --output-file"),
            vec![output, folder],
        ],
        Scanner::Trivy => vec![
            words("filesystem --scanners misconfig --config"),
            vec![OsStr::new(""), OsStr::new("--ignorefile"), OsStr::new("")],
            words("--quiet --disable-telemetry --skip-version-check --offline-scan --format sarif --output"),
            vec![output, folder],
        ],
    };
    parts.into_iter().flatten().map(OsStr::to_owned).collect()
}

/// Run one scanner. A failure of the scanner becomes a status, because the audit goes on without it.
pub fn run_scanner(scanner: Scanner, folder: &Path, scans: &Path) -> Result<ScannerResult> {
    let result = |status| ScannerResult { name: scanner, status, exit_code: None, message: None };
    let Some(program) = find_program(scanner.name()) else { return Ok(result(ScanStatus::NotInstalled)) };
    let output = scans.join(format!("{}.sarif", scanner.name()));
    let mut command = Command::new(program);
    command.args(arguments_for(scanner, folder, &output, &skill_folder()?.join("settings")));
    // Some scanners also read settings from the current folder.
    limit_git_of(&mut command).current_dir(scans).env("SEMGREP_SEND_METRICS", "off");
    let result = match run(&mut command, TIME_LIMIT) {
        Ok(Some(finished)) => interpret(scanner, &finished, output.is_file()),
        Ok(None) => result(ScanStatus::Timeout),
        // Installed, but broken.
        Err(error) => ScannerResult { message: Some(error.to_string()), ..result(ScanStatus::Failed) },
    };
    if result.status != ScanStatus::Done {
        discard(&output)?;
    }
    Ok(result)
}

/// What the end of a scanner means. `has_findings` tells whether it left its file.
pub fn interpret(scanner: Scanner, finished: &Output, has_findings: bool) -> ScannerResult {
    let result = |status| ScannerResult { name: scanner, status, exit_code: None, message: None };
    match (scanner, finished.status.code()) {
        (Scanner::OsvScanner, Some(OSV_NOTHING_TO_SCAN)) => result(ScanStatus::NothingToScan),
        (Scanner::OsvScanner, Some(OSV_FOUND_PROBLEMS)) | (_, Some(0)) if has_findings => result(ScanStatus::Done),
        (_, exit_code) => {
            let errors = String::from_utf8_lossy(&finished.stderr);
            let start = errors.trim().chars().count().saturating_sub(MAX_MESSAGE);
            let message = errors.trim().chars().skip(start).collect();
            ScannerResult { exit_code, message: Some(message), ..result(ScanStatus::Failed) }
        }
    }
}

/// An incomplete file would pass for the findings of a scanner that ended well.
fn discard(output: &Path) -> Result<()> {
    match fs::remove_file(output) {
        Err(error) if error.kind() != io::ErrorKind::NotFound => Err(AuditError::on(output)(error)),
        _ => Ok(()),
    }
}
