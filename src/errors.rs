//! Expected failures, in the shape that the session receives.

use std::fmt;
use std::io;
use std::path::Path;

pub type Result<T> = std::result::Result<T, AuditError>;

/// An expected failure. `code` is stable; the session translates it for the person.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AuditError {
    pub code: &'static str,
    pub message: String,
}

impl AuditError {
    pub fn new(code: &'static str, message: impl Into<String>) -> Self {
        Self { code, message: message.into() }
    }

    /// A failure of the system on one file or folder, such as a full disk.
    pub fn on(path: &Path) -> impl FnOnce(io::Error) -> Self {
        move |error| Self::new("system_error", format!("{}: {error}", path.display()))
    }
}

impl fmt::Display for AuditError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.message)
    }
}

impl std::error::Error for AuditError {}
