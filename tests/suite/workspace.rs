use std::env;
use std::fs::{self, Permissions};
use std::os::unix::fs::{PermissionsExt, symlink};
use std::path::{Path, PathBuf};

use serde_json::Value;
use veteran_audit::workspace::{self, MARKER, PREFIX};

use crate::support::Project;

/// An audit that is deleted even when the test fails.
struct Audit(PathBuf);

impl Audit {
    fn new() -> Self {
        Self(workspace::create().unwrap())
    }
}

impl Drop for Audit {
    fn drop(&mut self) {
        let _ = fs::set_permissions(&self.0, Permissions::from_mode(0o700));
        let _ = workspace::close(&self.0);
    }
}

fn assert_refused(folder: &Path) {
    assert_eq!(workspace::find(folder).unwrap_err().code, "not_an_audit", "{}", folder.display());
}

#[test]
fn deletes_its_own_folder_even_with_read_only_files() {
    let run = workspace::create().unwrap();
    fs::write(run.join("object"), "x").unwrap();
    fs::set_permissions(run.join("object"), Permissions::from_mode(0o400)).unwrap();
    assert_eq!(workspace::close(&run).unwrap(), run);
    assert!(!run.exists());
}

#[test]
fn refuses_any_other_folder() {
    let project = Project::new();
    let elsewhere = project.root.join(format!("{PREFIX}elsewhere"));
    fs::create_dir(&elsewhere).unwrap();
    fs::set_permissions(&elsewhere, Permissions::from_mode(0o700)).unwrap();
    for folder in [&elsewhere, &project.root] {
        fs::write(folder.join(MARKER), "").unwrap();
    }
    // As private as ours, so that only the name or the mark can refuse them.
    let private =
        |prefix| tempfile::Builder::new().prefix(prefix).permissions(Permissions::from_mode(0o700)).tempdir().unwrap();
    let (other_name, unmarked) = (private("other-"), private(PREFIX));
    fs::write(other_name.path().join(MARKER), "").unwrap();
    let run = Audit::new();
    for folder in [&project.root, &elsewhere, other_name.path(), unmarked.path(), &env::temp_dir(), &run.0.join("..")] {
        assert_refused(folder);
        assert_eq!(workspace::close(folder).unwrap_err().code, "not_an_audit");
        assert!(folder.exists());
    }
}

#[test]
fn refuses_a_folder_that_another_user_could_have_made() {
    let run = Audit::new();
    assert!(workspace::find(&run.0).is_ok());
    fs::set_permissions(&run.0, Permissions::from_mode(0o777)).unwrap();
    assert_refused(&run.0);
    assert!(!workspace::is_private(Path::new("/")), "it belongs to another user");
}

#[test]
fn refuses_a_link_to_an_audit() {
    let run = Audit::new();
    let link = run.0.with_extension("link");
    symlink(&run.0, &link).unwrap();
    let result = workspace::find(&link);
    fs::remove_file(&link).unwrap();
    assert_eq!(result.unwrap_err().code, "not_an_audit");
}

#[test]
fn a_skipped_or_broken_step_is_explained() {
    let project = Project::new();
    let plan = project.root.join("plan.json");
    assert_eq!(workspace::read_json::<Value>(&plan).unwrap_err().code, "step_missing");
    fs::write(&plan, "{").unwrap();
    assert_eq!(workspace::read_json::<Value>(&plan).unwrap_err().code, "broken_audit");
}
