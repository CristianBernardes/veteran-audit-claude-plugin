use std::env;
use std::ffi::OsString;
use std::process::Command;
use std::thread::sleep;
use std::time::Duration;

use veteran_audit::programs::{Running, find_program_in, run};
use veteran_audit::tools::Scanner;

use crate::support::{Project, script};

#[test]
fn never_runs_a_program_that_the_project_brings() {
    let project = Project::new();
    let installed = project.outside().join("bin/git");
    script(&project.root.join("git"), "");
    script(&installed, "");
    let relative = ["", ".", "project"].map(OsString::from);
    assert_eq!(find_program_in(&env::join_paths(&relative).unwrap(), "git"), None);
    // This one does exist from the folder where the tests run.
    assert_eq!(find_program_in("skills/audit/bin".as_ref(), "veteran-audit"), None);
    let folders = relative.into_iter().chain([installed.parent().unwrap().into()]);
    assert_eq!(find_program_in(&env::join_paths(folders).unwrap(), "git"), Some(installed));
}

#[test]
fn a_file_that_cannot_run_is_not_a_program() {
    let project = Project::new();
    project.write("git", "x");
    assert_eq!(find_program_in(project.root.as_os_str(), "git"), None);
}

#[test]
fn keeps_what_a_program_printed() {
    let output = run(Command::new("sh").args(["-c", "echo out; echo err >&2; exit 3"]), Duration::from_secs(10));
    let output = output.unwrap().unwrap();
    assert_eq!((output.stdout, output.stderr, output.status.code()), (b"out\n".into(), b"err\n".into(), Some(3)));
}

#[test]
fn a_slow_program_is_stopped_with_its_children() {
    let project = Project::new();
    let proof = project.root.join("alive");
    let children = format!("(sleep 1; echo x > '{}') & sleep 60", proof.display());
    let mut slow = Running::start(Command::new("sh").args(["-c", &children])).unwrap();
    assert!(slow.wait(Duration::from_millis(300)).unwrap().is_none());
    drop(slow);
    sleep(Duration::from_millis(1200));
    assert!(!proof.exists());
}

#[test]
fn suggests_how_to_install_only_what_is_missing() {
    assert!(Scanner::Trivy.status("Darwin", true).help.is_none());
    let help = Scanner::Gitleaks.status("Darwin", false).help.unwrap();
    assert_eq!(help.install.as_deref(), Some("brew install gitleaks"));
    assert_eq!(Scanner::Gitleaks.status("Linux", false).help.unwrap().install, None);
}
