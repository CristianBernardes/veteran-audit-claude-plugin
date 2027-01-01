use std::collections::BTreeSet;
use std::fs;

use veteran_audit::adapters::read_page;
use veteran_audit::contracts::{Adapter, Assignment, Depth, name_of};
use veteran_audit::groups::{Group, Level};
use veteran_audit::inventory::inspect;
use veteran_audit::plan::{Limits, ListedFile, Options, files_for, make_plan, split_batches};

use crate::support::Project;

fn repository() -> Project {
    let project = Project::new();
    project.git(&["init", "--quiet"]);
    fs::create_dir_all(project.outside().join("run/assignments")).unwrap();
    project
}

fn options() -> Options {
    Options {
        depth: Depth::Standard,
        only: Vec::new(),
        partner_does_security: false,
        excluded: BTreeSet::new(),
        adapter: Adapter::Any,
        small: false,
    }
}

fn plan(project: &Project, options: &Options) -> Vec<Assignment> {
    make_plan(&project.outside().join("run"), &inspect(&project.root).unwrap(), options).unwrap().list
}

fn names(assignments: &[Assignment]) -> Vec<&str> {
    assignments.iter().map(|assignment| assignment.name.as_str()).collect()
}

fn text_of(assignments: &[Assignment], name: &str) -> String {
    fs::read_to_string(&assignments.iter().find(|assignment| assignment.name == name).unwrap().file).unwrap()
}

#[test]
fn the_quick_auditor_covers_every_pillar_and_sees_tests() {
    let project = repository();
    project.write("src/app.py", "x\n");
    project.write("tests/test_app.py", "x\n");
    let all = plan(&project, &Options { depth: Depth::Quick, ..options() });
    assert_eq!(names(&all), ["general"]);
    let text = text_of(&all, "general");
    assert!(["tests/test_app.py", "`solid`", "`security`"].iter().all(|part| text.contains(part)));
    let security = plan(&project, &Options { depth: Depth::Quick, only: vec![Group::Security], ..options() });
    assert!(!text_of(&security, "general").contains("tests/test_app.py"));
}

#[test]
fn each_group_reads_what_matters_to_it_first() {
    let project = repository();
    project.write("src/quiet.py", "x\n".repeat(10));
    project.write("src/busy.py", "x\n".repeat(10));
    project.write("src/login.py", "x\n");
    project.write("tests/test_login.py", "x\n".repeat(90));
    project.write("README.md", "x\n");
    project.commit_all();
    project.write("src/busy.py", "y\n".repeat(10));
    project.commit_all();
    let inventory = inspect(&project.root).unwrap();
    for (group, expected) in [
        (Group::Security, vec!["src/login.py", "src/busy.py", "src/quiet.py"]),
        (Group::Code, vec!["src/busy.py", "src/quiet.py", "src/login.py"]),
        (Group::Confidence, vec!["README.md", "tests/test_login.py"]),
    ] {
        let files = files_for(group, &inventory, &BTreeSet::new());
        assert_eq!(files.iter().map(|file| file.path.as_str()).collect::<Vec<_>>(), expected);
    }
}

#[test]
fn a_file_with_a_secret_goes_to_no_auditor() {
    let project = repository();
    project.write("src/app.py", "x\n");
    project.write("src/leak.py", "x\n");
    project.write("README.md", "x\n");
    let excluded = BTreeSet::from(["src/leak.py".to_owned(), "README.md".to_owned()]);
    let assignments = plan(&project, &Options { excluded, ..options() });
    assert_eq!(names(&assignments), ["architecture", "code", "robustness", "security"]);
    for name in names(&assignments) {
        assert!(!text_of(&assignments, name).contains("leak.py"));
    }
}

#[test]
fn the_partner_replaces_our_security_auditor() {
    let project = repository();
    project.write("src/app.py", "x\n");
    project.write("README.md", "x");
    let assignments = plan(&project, &Options { partner_does_security: true, ..options() });
    assert_eq!(names(&assignments), ["architecture", "code", "robustness", "confidence"]);
}

#[test]
fn the_deep_audit_adds_an_overview() {
    let project = repository();
    project.write("src/app.py", "x\n");
    let only = vec![Group::Architecture];
    let assignments = plan(&project, &Options { depth: Depth::Deep, only, ..options() });
    assert_eq!(names(&assignments), ["architecture", "overview"]);
    assert_eq!(assignments[1].level, Some(Level::Strongest));
}

#[test]
fn batches_respect_the_limits() {
    let files = |total: usize| (0..total).map(|number| ListedFile { path: number.to_string(), lines: 10 }).collect();
    let sizes = |total, limits| split_batches(files(total), limits).iter().map(Vec::len).collect::<Vec<_>>();
    assert_eq!(sizes(10, Limits { files: 3, lines: 25, batches: 2 }), [2, 2]);
    assert_eq!(sizes(10, Limits { files: 4, lines: 1000, batches: 9 }), [4, 4, 2]);
    assert_eq!(sizes(0, Limits { files: 3, lines: 25, batches: 2 }), [0_usize; 0]);
}

#[test]
fn a_small_context_gets_shorter_assignments_with_the_same_code() {
    let project = repository();
    for number in 0..6 {
        project.write(&format!("src/file{number}.py"), "x\n".repeat(600));
    }
    let only = vec![Group::Code];
    assert_eq!(names(&plan(&project, &Options { only: only.clone(), ..options() })), ["code"]);
    // One file per assignment, up to the same 4000 lines in total.
    let small = plan(&project, &Options { only, small: true, ..options() });
    assert_eq!(names(&small), ["code-1", "code-2", "code-3", "code-4"]);
}

#[test]
fn a_long_file_is_searched_instead_of_read() {
    let project = repository();
    project.write("src/app.py", "x\n".repeat(1001));
    let assignments = plan(&project, &Options { only: vec![Group::Code], ..options() });
    assert!(text_of(&assignments, "code").contains("src/app.py (1001 lines: search it"));
}

#[test]
fn only_claude_code_receives_names_of_models() {
    let project = repository();
    project.write("src/app.py", "x\n");
    let only = vec![Group::Code];
    let known = plan(&project, &Options { only: only.clone(), adapter: Adapter::ClaudeCode, ..options() });
    assert_eq!((known[0].model.as_deref(), known[0].level), (Some("sonnet"), None));
    assert!(text_of(&known, "code").contains("Answer only with the JSON"));
    let other = plan(&project, &Options { only, ..options() });
    assert_eq!((other[0].model.as_deref(), other[0].level), (None, Some(Level::Medium)));
    assert!(text_of(&other, "code").contains(" check "));
}

#[test]
fn older_languages_get_their_own_advice() {
    let project = repository();
    project.write("src/app.py", "x\n");
    let options = Options { only: vec![Group::Code], ..options() };
    assert!(!text_of(&plan(&project, &options), "code").contains("copybook"));
    project.write("PAYROLL.CBL", "x\n");
    assert!(text_of(&plan(&project, &options), "code").contains("copybook"));
}

#[test]
fn every_pillar_is_explained_in_its_checklist() {
    for group in Group::ALL {
        let checklist = read_page("checklists", group.name()).unwrap();
        for pillar in group.pillars() {
            assert!(checklist.contains(&format!("`{}`", name_of(pillar))), "{pillar:?}");
        }
    }
}
