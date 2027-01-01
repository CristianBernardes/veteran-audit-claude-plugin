//! Finds where a path really leads, also when its end does not exist yet.

use std::collections::VecDeque;
use std::env;
use std::ffi::OsString;
use std::io;
use std::path::{Component, Path, PathBuf};

use crate::errors::{AuditError, Result};

/// The same limit as Linux, which also stops a link that leads to itself.
const MAX_LINKS: usize = 40;

/// The absolute path with every link followed. What does not exist is kept as it was written.
pub fn resolve(path: &Path) -> io::Result<PathBuf> {
    let mut pending = parts_of(&absolute(path)?);
    let mut resolved = PathBuf::from("/");
    let mut links = 0;
    while let Some(part) = pending.pop_front() {
        if part == ".." {
            resolved.pop();
            continue;
        }
        let candidate = resolved.join(&part);
        if !candidate.is_symlink() {
            resolved = candidate;
            continue;
        }
        links += 1;
        if links > MAX_LINKS {
            return Err(io::Error::other("too many links"));
        }
        let destination = candidate.read_link()?;
        if destination.is_absolute() {
            resolved = PathBuf::from("/");
        }
        for part in parts_of(&destination).into_iter().rev() {
            pending.push_front(part);
        }
    }
    Ok(resolved)
}

fn absolute(path: &Path) -> io::Result<PathBuf> {
    Ok(if path.is_absolute() { path.to_path_buf() } else { env::current_dir()?.join(path) })
}

fn parts_of(path: &Path) -> VecDeque<OsString> {
    path.components()
        .filter(|part| matches!(part, Component::Normal(_) | Component::ParentDir))
        .map(|part| part.as_os_str().to_owned())
        .collect()
}

/// The path with each `..` removed by the text alone, as a program that never looks at the links reads it.
pub fn without_parents(path: &Path) -> PathBuf {
    let mut simple = PathBuf::new();
    for part in path.components() {
        match part {
            Component::ParentDir => {
                simple.pop();
            }
            Component::CurDir => {}
            other => simple.push(other),
        }
    }
    simple
}

/// Replaces a leading `~` with the person's home, as a shell does.
pub fn expand_home(path: &str) -> Result<PathBuf> {
    let Some(rest) = path.strip_prefix('~') else { return Ok(PathBuf::from(path)) };
    if !rest.is_empty() && !rest.starts_with('/') {
        return Err(AuditError::new("unsupported_path", "The home of another user is not accepted."));
    }
    let home = env::home_dir().ok_or_else(|| AuditError::new("unsupported_path", "Your home folder is unknown."))?;
    Ok(home.join(rest.trim_start_matches('/')))
}

pub fn existing_folder(path: &str) -> Result<PathBuf> {
    let not_found = || AuditError::new("folder_not_found", "The folder does not exist.");
    let folder = resolve(&expand_home(path)?).map_err(|_| not_found())?;
    if !folder.is_dir() {
        return Err(not_found());
    }
    if folder.to_str().is_none() {
        return Err(AuditError::new("unsupported_path", "The path of the folder is not UTF-8."));
    }
    Ok(folder)
}

/// The path as text, for a message or for a file that the steps share.
pub fn text(path: &Path) -> String {
    path.to_string_lossy().into_owned()
}
