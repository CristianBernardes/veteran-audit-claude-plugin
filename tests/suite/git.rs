use std::os::unix::process::ExitStatusExt;
use std::process::{ExitStatus, Output};

use veteran_audit::git::{current_commit, find_repository, interpret_repository, is_ignored};

use crate::support::Project;

#[test]
fn finds_the_repository_from_a_subfolder() {
    let project = Project::new();
    project.write("api/a.py", "x");
    assert_eq!(find_repository(&project.root).unwrap(), None);
    project.git(&["init", "--quiet"]);
    assert_eq!(find_repository(&project.root.join("api")).unwrap(), Some(project.root.clone()));
    assert_eq!(current_commit(&project.root).unwrap(), None);
    project.commit_all();
    assert_eq!(current_commit(&project.root).unwrap().unwrap(), project.git(&["rev-parse", "HEAD"]).trim());
}

#[test]
fn a_tracked_file_is_never_ignored() {
    let project = Project::new();
    project.git(&["init", "--quiet"]);
    let tracked = project.write("notes/a.md", "x");
    project.commit_all();
    project.write(".gitignore", "notes/\n");
    assert!(!is_ignored(&project.root, &tracked).unwrap());
    assert!(is_ignored(&project.root, &project.root.join("notes/b.md")).unwrap());
}

#[test]
fn the_projects_settings_cannot_move_the_root() {
    let project = Project::new();
    project.git(&["init", "--quiet"]);
    let other = project.outside().join("other");
    std::fs::create_dir(&other).unwrap();
    project.git(&["config", "core.worktree", other.to_str().unwrap()]);
    assert_eq!(find_repository(&project.root).unwrap_err().code, "git_refused");
}

#[test]
fn a_repository_that_git_refuses_is_not_treated_as_unversioned() {
    let project = Project::new();
    let stderr = b"fatal: detected dubious ownership in repository".to_vec();
    let refusal = Output { status: ExitStatus::from_raw(128 << 8), stdout: Vec::new(), stderr };
    assert_eq!(interpret_repository(&project.root, &refusal).unwrap_err().code, "git_refused");
}
