//! Validates the audit target and downloads it, when it is a URL, without running anything from it.

use std::fs::{self, File};
use std::io::{self, Read, Seek, SeekFrom};
use std::path::Path;
use std::process::{Command, Stdio};
use std::sync::LazyLock;
use std::time::{Duration, Instant};

use regex::Regex;
use unicode_normalization::UnicodeNormalization;

use crate::errors::{AuditError, Result};
use crate::git::{NOWHERE, clean_environment, current_commit, program};
use crate::programs::Running;

const MEGABYTE: u64 = 1024 * 1024;
const MAX_MESSAGE_BYTES: u64 = 500;
/// An empty file also takes space on the disk, and a small download can hold millions of them.
pub const BYTES_PER_ENTRY: u64 = 512;
const BETWEEN_MEASURES: Duration = Duration::from_millis(500);
const PAGE_MARKERS: [&str; 7] = ["/tree/", "/blob/", "/commit/", "/pull/", "/-/", "/src/branch/", "/src/commit/"];

static SCP_ADDRESS: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^[\w.-]+@[\w.-]+:").expect("valid pattern"));

/// How much a download may take.
pub struct Limits {
    pub bytes: u64,
    pub time: Duration,
}

pub const LIMITS: Limits = Limits { bytes: 500 * MEGABYTE, time: Duration::from_secs(300) };

pub fn looks_remote(target: &str) -> bool {
    target.contains("://") || target.contains("::") || SCP_ADDRESS.is_match(target)
}

/// The parts of an address that matter here. The query and the fragment are left out.
struct Address<'a> {
    scheme: String,
    server: &'a str,
    path: &'a str,
}

fn split(url: &str) -> Address<'_> {
    let (scheme, rest) = url.split_once("://").unwrap_or(("", url));
    let rest = &rest[..rest.find(['?', '#']).unwrap_or(rest.len())];
    let (server, path) = rest.split_at(rest.find('/').unwrap_or(rest.len()));
    Address { scheme: scheme.to_ascii_lowercase(), server, path }
}

/// The name of the server without its port, or None when one of them is malformed.
fn host_of(server: &str) -> Option<&str> {
    let (host, port) = match server.strip_prefix('[').and_then(|rest| rest.split_once(']')) {
        Some((host, rest)) => (host, if rest.is_empty() { "" } else { rest.strip_prefix(':')? }),
        None => server.split_once(':').unwrap_or((server, "")),
    };
    let is_port = port.is_empty() || (port.bytes().all(|byte| byte.is_ascii_digit()) && port.parse::<u16>().is_ok());
    // Some letters become `/` or `@` when they are normalized, and would change the server after this check.
    let changes = |letter: char| !letter.is_ascii() && letter.nfkc().any(|part| "/?#@:".contains(part));
    let is_host = !host.is_empty() && !host.starts_with('-') && !host.contains(['[', ']']) && !host.contains(changes);
    (is_port && is_host).then_some(host)
}

/// The address to download, or the reason for the refusal.
pub fn validate_url(url: &str) -> Result<String> {
    if url.contains(|letter: char| letter.is_whitespace() || letter.is_ascii_control() || letter == '\\') {
        return Err(AuditError::new("invalid_url", "The address has spaces or control characters."));
    }
    let Address { scheme, server, path } = split(url);
    if scheme != "https" {
        return Err(AuditError::new("unsupported_protocol", "Only https:// addresses are accepted."));
    }
    if server.contains('@') {
        return Err(AuditError::new("credential_in_url", "Remove the user or password from the address."));
    }
    if host_of(server).is_none() || path.trim_matches('/').is_empty() {
        return Err(AuditError::new("invalid_url", "The address does not point to a repository."));
    }
    if PAGE_MARKERS.iter().any(|marker| format!("{path}/").contains(marker)) {
        return Err(AuditError::new("page_link", "This is the link of a page. Use the address of the repository."));
    }
    Ok(format!("{scheme}://{server}{}", path.trim_end_matches('/')))
}

/// A name for the report's folder, such as `github.com__owner__project`.
pub fn report_name(url: &str) -> String {
    let Address { server, path, .. } = split(url);
    let name = format!("{}{}", host_of(server).unwrap_or_default().to_lowercase(), path.trim_end_matches('/'));
    // Two underscores, because `owner/my-project` and `owner-my/project` must not share a report.
    name.strip_suffix(".git").unwrap_or(&name).replace('/', "__")
}

pub fn clone_command(url: &str, destination: &Path, use_my_git: bool) -> Result<Command> {
    let mut command = Command::new(program()?);
    let no_hooks = format!("core.hooksPath={NOWHERE}");
    command
        .args(["-c", &no_hooks, "clone", "--quiet", "--template=", "--depth", "1", "--single-branch", "--no-tags"])
        .args(["--no-recurse-submodules", "--config", "core.symlinks=false", "--config", &no_hooks, "--", url])
        .arg(destination);
    clean_environment(&mut command).env("GIT_LFS_SKIP_SMUDGE", "1");
    if use_my_git {
        // A private repository needs the person's credential, and many people rewrite https to ssh.
        command.envs([("GIT_ALLOW_PROTOCOL", "https:ssh"), ("GIT_SSH_COMMAND", "ssh -oBatchMode=yes")]);
    } else {
        command.envs([
            ("GIT_ALLOW_PROTOCOL", "https"),
            ("GIT_CONFIG_GLOBAL", NOWHERE),
            ("GIT_CONFIG_NOSYSTEM", "1"),
            // Without a home, Git finds no saved password (`.netrc`) to send before the person agrees.
            ("HOME", NOWHERE),
            ("XDG_CONFIG_HOME", NOWHERE),
            ("GIT_ASKPASS", ""),
            ("SSH_ASKPASS", ""),
        ]);
    }
    Ok(command)
}

/// What the folder takes on the disk. A part that cannot be measured counts as over the limit.
pub fn folder_size(folder: &Path) -> Result<u64> {
    let mut total = 0;
    let mut pending = vec![folder.to_path_buf()];
    while let Some(folder) = pending.pop() {
        let Some(entries) = unless_it_vanished(fs::read_dir(&folder))? else { continue };
        for entry in entries {
            let Some(entry) = unless_it_vanished(entry)? else { continue };
            let Some(details) = unless_it_vanished(entry.metadata())? else { continue };
            total += BYTES_PER_ENTRY;
            if details.is_dir() {
                pending.push(entry.path());
            } else {
                total += details.len();
            }
        }
    }
    Ok(total)
}

/// Git renames and deletes its temporary files while it downloads.
pub fn unless_it_vanished<T>(result: io::Result<T>) -> Result<Option<T>> {
    match result {
        Ok(value) => Ok(Some(value)),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(None),
        Err(_) => Err(AuditError::new("too_large", "The repository has folders too deep to measure.")),
    }
}

/// Run a download that fills `destination`, and stop it when it passes a limit.
pub fn download(command: &mut Command, destination: &Path, limits: &Limits) -> Result<()> {
    // Beside the copy, so that what the server writes here also counts for the limit.
    let folder = destination.parent().unwrap_or(destination);
    let log = folder.join("download.log");
    let messages = File::create(&log).map_err(AuditError::on(&log))?;
    let failed = |error: io::Error| AuditError::new("download_failed", error.to_string());
    let mut download = Running::start(command.stdout(Stdio::null()).stderr(messages)).map_err(failed)?;
    let start = Instant::now();
    loop {
        let finished = download.wait(BETWEEN_MEASURES.min(limits.time)).map_err(failed)?;
        if folder_size(folder)? > limits.bytes {
            let megabytes = limits.bytes / MEGABYTE;
            return Err(AuditError::new("too_large", format!("The repository is over {megabytes} MB.")));
        }
        if let Some(output) = finished {
            let explain = || Err(AuditError::new("download_failed", last_message(&log)));
            return if output.status.success() { Ok(()) } else { explain() };
        }
        if start.elapsed() >= limits.time {
            let seconds = limits.time.as_secs();
            return Err(AuditError::new("download_timeout", format!("The download took over {seconds} seconds.")));
        }
    }
}

fn last_message(log: &Path) -> String {
    let read = || -> io::Result<Vec<u8>> {
        let mut file = File::open(log)?;
        let length = file.metadata()?.len();
        file.seek(SeekFrom::Start(length.saturating_sub(MAX_MESSAGE_BYTES)))?;
        let mut end = Vec::new();
        file.read_to_end(&mut end)?;
        Ok(end)
    };
    read().map_or_else(|error| error.to_string(), |end| String::from_utf8_lossy(&end).trim().to_owned())
}

/// Download the repository, which must have at least one commit.
pub fn fetch(url: &str, destination: &Path, use_my_git: bool) -> Result<()> {
    download(&mut clone_command(&validate_url(url)?, destination, use_my_git)?, destination, &LIMITS)?;
    match current_commit(destination)? {
        Some(_) => Ok(()),
        None => Err(AuditError::new("empty_repository", "The repository has no commits.")),
    }
}
