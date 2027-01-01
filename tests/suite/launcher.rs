//! The program that goes with the plugin, called as Claude Code and the other agents call it.

use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};

use serde_json::Value;

use crate::support::{Project, copy, hook, reply_of};

fn launcher() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("skills/audit/bin/veteran-audit")
}

/// The launcher alone, as it is found in a system that has no program yet.
fn without_program(project: &Project) -> Command {
    let alone = project.outside().join("veteran-audit");
    copy(&launcher(), &alone);
    Command::new(alone)
}

fn start(project: &Project, launcher: &Path) -> Output {
    Command::new(launcher).arg("start").arg(&project.root).env("TMPDIR", project.outside()).output().unwrap()
}

#[test]
fn the_plugin_has_the_program_ready() {
    let project = Project::new();
    project.write("app.py", "x\n");
    let reply = reply_of(&start(&project, &launcher())).unwrap();
    assert!(Path::new(reply["run"].as_str().unwrap()).is_dir());
    assert!(reply["guide"].as_str().unwrap().len() > 100);
}

#[test]
fn the_skill_works_alone_in_another_folder() {
    let project = Project::new();
    project.write("app.py", "x\n");
    let skill = project.outside().join("copied skill");
    copy(launcher().parent().unwrap().parent().unwrap(), &skill);
    let reply = reply_of(&start(&project, &skill.join("bin/veteran-audit"))).unwrap();
    assert!(reply["guide"].as_str().unwrap().len() > 100);
}

#[test]
fn another_system_is_refused_without_disturbing_the_session() {
    let project = Project::new();
    let output = without_program(&project).arg("start").arg(&project.root).output().unwrap();
    let reply: Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!((output.status.code(), reply["error"].as_str()), (Some(2), Some("unsupported_system")));
    for name in ["guard", "collect"] {
        assert_eq!(reply_of(&hook(&mut without_program(&project), name, "{}")), None);
    }
}

#[test]
fn the_program_has_no_path_of_the_computer_that_built_it() {
    let folder = launcher().parent().unwrap().join("Linux-x86_64/veteran-audit");
    let program = String::from_utf8_lossy(&fs::read(folder).unwrap()).into_owned();
    assert!(!program.contains(env!("CARGO_MANIFEST_DIR")) && !program.contains("/home/"));
}

/// Claude Code only updates a plugin when its version changes.
#[test]
fn the_program_and_the_plugin_have_the_same_version() {
    let manifest = fs::read(Path::new(env!("CARGO_MANIFEST_DIR")).join(".claude-plugin/plugin.json")).unwrap();
    let manifest: Value = serde_json::from_slice(&manifest).unwrap();
    let output = Command::new(launcher()).arg("--version").output().unwrap();
    let version = format!("veteran-audit {}\n", manifest["version"].as_str().unwrap());
    assert_eq!(String::from_utf8(output.stdout).unwrap(), version);
}
