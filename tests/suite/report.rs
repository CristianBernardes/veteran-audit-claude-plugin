use std::fs::{self, Permissions};
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;

use serde_json::json;
use veteran_audit::errors::Result;
use veteran_audit::report::{END, Place, START, Saved, is_cited, place_for, require_findings, save};

use crate::support::{Project, fake_github_token, finding};

/// A project, and a report that is ready to be saved in it.
struct Delivery {
    project: Project,
    report: PathBuf,
}

impl Delivery {
    fn without_git() -> Self {
        let project = Project::new();
        let report = project.outside().join("report.md");
        fs::write(&report, "# Report\n").unwrap();
        Self { project, report }
    }

    fn new() -> Self {
        let delivery = Self::without_git();
        delivery.project.git(&["init", "--quiet"]);
        delivery
    }

    fn target(&self) -> &str {
        self.project.root.to_str().unwrap()
    }

    fn save(&self, create: bool) -> Result<Saved> {
        save(self.target(), &self.report, None, create)
    }

    fn refusal(&self, create: bool) -> &'static str {
        self.save(create).unwrap_err().code
    }

    fn place(&self) -> Place {
        place_for(self.target(), None).unwrap()
    }

    fn saved_text(&self) -> String {
        fs::read_to_string(self.project.root.join(".docs/SCRATCHPAD.md")).unwrap()
    }

    fn status(&self) -> String {
        self.project.git(&["status", "--porcelain", "--untracked-files=all"])
    }
}

#[test]
fn creates_a_folder_only_with_consent() {
    let delivery = Delivery::new();
    assert!(delivery.place().needs_consent);
    assert_eq!(delivery.refusal(false), "needs_consent");
    assert_eq!(fs::read_dir(&delivery.project.root).unwrap().count(), 1, "only .git was expected");
    delivery.save(true).unwrap();
    assert!(delivery.saved_text().contains("# Report"));
    assert_eq!(delivery.status(), "");
    delivery.project.git(&["add", "--all"]);
    assert_eq!(delivery.project.git(&["ls-files"]), "");
}

#[test]
fn uses_an_ignored_folder_without_asking() {
    let delivery = Delivery::new();
    delivery.project.write(".gitignore", ".notes/\n");
    fs::create_dir(delivery.project.root.join(".notes")).unwrap();
    delivery.project.commit_all();
    delivery.save(false).unwrap();
    assert!(delivery.project.root.join(".notes/SCRATCHPAD.md").exists());
    assert_eq!(delivery.status(), "");
}

#[test]
fn avoids_a_versioned_folder() {
    let delivery = Delivery::new();
    delivery.project.write(".docs/guide.md", "x");
    delivery.project.commit_all();
    assert_eq!(delivery.place().folder, ".veteran-audit");
    delivery.save(true).unwrap();
    assert_eq!(delivery.status(), "");
    assert!(!delivery.place().needs_consent, "the second audit uses the same folder");
}

#[test]
fn says_when_no_folder_is_safe() {
    let delivery = Delivery::new();
    delivery.project.write(".docs/guide.md", "x");
    delivery.project.write(".veteran-audit", "x");
    assert_eq!(delivery.refusal(true), "no_safe_folder");
}

#[test]
fn a_similar_path_does_not_count_as_a_mention() {
    let defect = finding(json!({"line": 5}));
    for (text, expected) in [
        ("`a.py:5`", true),
        ("a.py:5", true),
        ("data.py:5", false),
        ("src/a.py:5", false),
        ("ça.py:5", false),
        ("a.py:50", false),
        ("a.py:50 a.py:5", true),
    ] {
        assert_eq!(is_cited(&defect, text), expected, "{text}");
    }
}

#[test]
fn avoids_a_report_that_git_already_tracks() {
    let delivery = Delivery::new();
    delivery.project.write(".docs/SCRATCHPAD.md", "mine");
    delivery.project.commit_all();
    delivery.project.write(".gitignore", ".docs/\n");
    delivery.save(true).unwrap();
    assert_eq!(delivery.saved_text(), "mine");
}

#[test]
fn never_follows_a_link_to_another_folder() {
    let delivery = Delivery::new();
    let outside = delivery.project.outside().join("outside");
    fs::create_dir(&outside).unwrap();
    delivery.project.write(".gitignore", ".docs\n");
    delivery.project.link(".docs", &outside);
    delivery.save(true).unwrap();
    assert_eq!(fs::read_dir(&outside).unwrap().count(), 0);
}

#[test]
fn refuses_a_report_that_is_a_link() {
    let delivery = Delivery::new();
    let outside = delivery.project.outside().join("outside.md");
    fs::write(&outside, "x").unwrap();
    delivery.project.write(".gitignore", ".docs/\n");
    fs::create_dir(delivery.project.root.join(".docs")).unwrap();
    delivery.project.link(".docs/SCRATCHPAD.md", &outside);
    assert_eq!(delivery.refusal(true), "link_in_path");
    assert_eq!(fs::read_to_string(outside).unwrap(), "x");
}

#[test]
fn a_subfolder_uses_the_root_of_the_repository() {
    let delivery = Delivery::new();
    delivery.project.write("api/app.py", "x");
    let api = delivery.project.root.join("api");
    save(api.to_str().unwrap(), &delivery.report, None, true).unwrap();
    assert!(delivery.saved_text().contains("# Report"));
}

#[test]
fn keeps_what_the_person_wrote() {
    let delivery = Delivery::new();
    delivery.save(true).unwrap();
    let path = delivery.project.root.join(".docs/SCRATCHPAD.md");
    fs::write(&path, format!("minhas anotações  \r\n{}after\n", delivery.saved_text())).unwrap();
    fs::set_permissions(&path, Permissions::from_mode(0o640)).unwrap();
    fs::write(&delivery.report, "# Second\n").unwrap();
    assert!(delivery.save(false).unwrap().updated);
    let text = delivery.saved_text();
    assert!(text.starts_with("minhas anotações  \r\n") && text.ends_with("after\n"));
    assert!(text.contains("# Second") && !text.contains("# Report"));
    assert_eq!(path.metadata().unwrap().permissions().mode() & 0o777, 0o640);
}

#[test]
fn adds_its_section_to_an_existing_file() {
    let delivery = Delivery::new();
    delivery.project.write(".gitignore", ".docs/\n");
    for (mine, gap) in [("mine\n", "\n"), ("mine", "\n\n")] {
        delivery.project.write(".docs/SCRATCHPAD.md", mine);
        delivery.save(false).unwrap();
        assert!(delivery.saved_text().starts_with(&format!("{mine}{gap}{START}")));
    }
}

#[test]
fn refuses_to_guess_when_the_markers_are_broken() {
    let delivery = Delivery::new();
    delivery.project.write(".gitignore", ".docs/\n");
    for text in [START.to_owned(), format!("{END}{START}"), format!("{START}{START}{END}")] {
        delivery.project.write(".docs/SCRATCHPAD.md", &text);
        assert_eq!(delivery.refusal(false), "broken_markers");
        assert_eq!(delivery.saved_text(), text);
    }
}

#[test]
fn leaves_a_file_in_another_encoding_untouched() {
    let delivery = Delivery::new();
    delivery.project.write(".gitignore", ".docs/\n");
    let path = delivery.project.write(".docs/SCRATCHPAD.md", b"\xff\xfeanota\xe7\xe3o");
    assert_eq!(delivery.refusal(false), "not_utf8");
    assert_eq!(fs::read(path).unwrap(), b"\xff\xfeanota\xe7\xe3o");
}

#[test]
fn a_failed_write_keeps_the_previous_report() {
    let delivery = Delivery::new();
    delivery.save(true).unwrap();
    let (folder, before) = (delivery.project.root.join(".docs"), delivery.saved_text());
    fs::write(&delivery.report, "# Second\n").unwrap();
    fs::set_permissions(&folder, Permissions::from_mode(0o500)).unwrap();
    let refusal = delivery.refusal(false);
    fs::set_permissions(&folder, Permissions::from_mode(0o700)).unwrap();
    assert_eq!((refusal, delivery.saved_text()), ("system_error", before));
    assert_eq!(fs::read_dir(&folder).unwrap().count(), 2);
}

#[test]
fn masks_secrets_before_saving() {
    let delivery = Delivery::new();
    fs::write(&delivery.report, format!("token {}", fake_github_token())).unwrap();
    delivery.save(true).unwrap();
    assert!(!delivery.saved_text().contains(&fake_github_token()));
}

#[test]
fn text_from_the_project_does_nothing_in_the_report() {
    let delivery = Delivery::new();
    fs::write(&delivery.report, "![](https://a.example/x) <!-- hidden `<b>` and a < b").unwrap();
    delivery.save(true).unwrap();
    assert!(delivery.saved_text().contains("!\\[](https://a.example/x) &lt;!-- hidden `<b>` and a < b"));
}

#[test]
fn warns_about_text_that_is_not_ours() {
    let delivery = Delivery::new();
    assert!(!delivery.save(true).unwrap().has_other_text);
    let text = format!("Nothing was found.\n{}", delivery.saved_text());
    delivery.project.write(".docs/SCRATCHPAD.md", text);
    assert!(delivery.save(false).unwrap().has_other_text);
}

#[test]
fn a_secret_shaped_text_cannot_hide_the_findings_after_it() {
    let delivery = Delivery::new();
    fs::write(&delivery.report, concat!("-----BEGIN ", "PRIVATE KEY-----\n`a.py:1`")).unwrap();
    assert_eq!(require_findings(&delivery.report, &[finding(json!({}))]).unwrap_err().code, "report_incomplete");
}

#[test]
fn avoids_a_folder_with_the_same_name_in_other_case() {
    let delivery = Delivery::new();
    delivery.project.write(".gitignore", ".docs/\n");
    delivery.project.write(".docs/scratchpad.md", "versioned");
    assert_eq!(delivery.place().folder, ".veteran-audit");
}

#[test]
fn the_projects_settings_cannot_move_the_report() {
    let delivery = Delivery::new();
    let other = delivery.project.outside().join("other");
    fs::create_dir(&other).unwrap();
    delivery.project.git(&["config", "core.worktree", other.to_str().unwrap()]);
    assert_eq!(delivery.refusal(true), "git_refused");
    assert_eq!(fs::read_dir(&other).unwrap().count(), 0);
}

#[test]
fn the_repository_name_cannot_leave_the_folder() {
    let delivery = Delivery::new();
    let save_as = |name| save(delivery.target(), &delivery.report, Some(name), true);
    let docs = delivery.project.root.join(".docs");
    assert_eq!(save_as("../..").unwrap_err().code, "invalid_name");
    assert!(save_as("../../github.com/owner/project").unwrap().report.starts_with(docs.to_str().unwrap()));
}

#[test]
fn without_git_the_new_folder_is_born_protected() {
    let delivery = Delivery::without_git();
    delivery.save(true).unwrap();
    assert_eq!(fs::read_to_string(delivery.project.root.join(".docs/.gitignore")).unwrap(), "*\n");
    assert!(!delivery.place().needs_consent);
}

#[test]
fn a_report_that_git_tracks_inside_an_ignored_folder_is_refused() {
    let delivery = Delivery::new();
    let tracked = delivery.project.write(".docs/owner/SCRATCHPAD.md", "mine\n");
    delivery.project.commit_all();
    delivery.project.write(".docs/.gitignore", "*\n");
    let refusal = save(delivery.target(), &delivery.report, Some("owner"), true).unwrap_err();
    assert_eq!(refusal.code, "not_ignored");
    assert_eq!(fs::read_to_string(tracked).unwrap(), "mine\n");
}
