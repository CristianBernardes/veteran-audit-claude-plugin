//! The private temporary folder that holds everything about one audit until it ends.

use std::env;
use std::fs::{self, File, Permissions};
use std::io::{self, BufWriter, Write};
use std::os::unix::fs::{MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};

use serde::Serialize;
use serde::de::DeserializeOwned;
use serde_json::Serializer;
use serde_json::ser::PrettyFormatter;

use crate::errors::{AuditError, Result};
use crate::paths::resolve;

pub const PREFIX: &str = "veteran-audit-";
pub const MARKER: &str = ".veteran-audit-run";
pub const ASSIGNMENTS: &str = "assignments";
pub const FINDINGS: &str = "findings";
pub const SCANS: &str = "scans";
// The files of an audit, in the order in which the steps write them.
pub const STATE: &str = "state.json";
pub const INVENTORY: &str = "inventory.json";
pub const PLAN: &str = "plan.json";
pub const SCAN: &str = "scan.json";
pub const READ_LOG: &str = "files_read.txt";
pub const MERGED: &str = "merged.json";
pub const VERDICT: &str = "verdict.json";
pub const FINISHED: &str = "finished.json";
pub const DRAFT: &str = "draft.md";
pub const REPORT: &str = "report.md";
pub const SAVED: &str = "saved";

const WRITABLE_BY_OTHERS: u32 = 0o022;

pub fn create() -> Result<PathBuf> {
    let temporary = env::temp_dir();
    let folder = tempfile::Builder::new()
        .prefix(PREFIX)
        .permissions(Permissions::from_mode(0o700))
        .tempdir_in(&temporary)
        .map_err(AuditError::on(&temporary))?;
    for name in [ASSIGNMENTS, FINDINGS, SCANS] {
        fs::create_dir(folder.path().join(name)).map_err(AuditError::on(folder.path()))?;
    }
    write(&folder.path().join(MARKER), "")?;
    let path = resolve(folder.path()).map_err(AuditError::on(folder.path()))?;
    let _ = folder.keep(); // From here on, `close` is what deletes it.
    Ok(path)
}

/// The audit folder, after confirming that `create` made it.
pub fn find(path: &Path) -> Result<PathBuf> {
    let refuse = |message: &str| AuditError::new("not_an_audit", message);
    let has_our_name = path.file_name().is_some_and(|name| name.to_string_lossy().starts_with(PREFIX));
    if !has_our_name || path.is_symlink() || !path.join(MARKER).is_file() || !is_private(path) {
        return Err(refuse("This folder was not created by Veteran Audit."));
    }
    let not_temporary = || refuse("This folder is not in the system's temporary folder.");
    let folder = resolve(path).map_err(|_| not_temporary())?;
    let temporary = resolve(&env::temp_dir()).map_err(|_| not_temporary())?;
    if folder.parent() == Some(&temporary) { Ok(folder) } else { Err(not_temporary()) }
}

/// Another user of the machine could leave a folder with our name, to open other paths to the agents.
pub fn is_private(folder: &Path) -> bool {
    folder.metadata().is_ok_and(|details| {
        details.uid() == rustix::process::getuid().as_raw() && details.mode() & WRITABLE_BY_OTHERS == 0
    })
}

/// Delete the audit folder, and refuse any other.
pub fn close(path: &Path) -> Result<PathBuf> {
    let folder = find(path)?;
    fs::remove_dir_all(&folder).map_err(AuditError::on(&folder))?;
    Ok(folder)
}

pub fn write(path: &Path, text: &str) -> Result<()> {
    fs::write(path, text).map_err(AuditError::on(path))
}

pub fn write_json(path: &Path, data: &impl Serialize) -> Result<()> {
    let save = || -> io::Result<()> {
        let mut file = BufWriter::new(File::create(path)?);
        data.serialize(&mut Serializer::with_formatter(&mut file, PrettyFormatter::with_indent(b" ")))?;
        file.flush()
    };
    save().map_err(AuditError::on(path))
}

pub fn read_json<T: DeserializeOwned>(path: &Path) -> Result<T> {
    let name = path.file_name().unwrap_or_default().to_string_lossy();
    let text = fs::read(path).map_err(|error| match error.kind() {
        io::ErrorKind::NotFound => {
            AuditError::new("step_missing", format!("{name} does not exist yet. Run the previous step first."))
        }
        _ => AuditError::on(path)(error),
    })?;
    serde_json::from_slice(&text)
        .map_err(|error| AuditError::new("broken_audit", format!("{name} was changed or is incomplete: {error}.")))
}
