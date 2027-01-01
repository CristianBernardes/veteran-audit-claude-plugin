use std::collections::HashMap;
use std::ffi::{OsStr, OsString};
use std::fs;
use std::io;
use std::path::PathBuf;
use std::process::Command;
use std::time::{Duration, Instant};

use veteran_audit::errors::Result;
use veteran_audit::target::{
    BYTES_PER_ENTRY, LIMITS, Limits, clone_command, download, folder_size, looks_remote, report_name,
    unless_it_vanished, validate_url,
};

use crate::support::{Project, script};

#[test]
fn accepts_https_from_any_server() {
    for url in [
        "https://github.com/owner/project",
        "https://gitlab.com/group/subgroup/project.git",
        "https://git.example.com:8443/owner/project",
        "https://[::1]:8443/owner/project",
    ] {
        assert_eq!(validate_url(url).unwrap(), url);
    }
}

#[test]
fn drops_query_and_fragment() {
    assert_eq!(validate_url("HTTPS://a.com/b/c/?x=1#y").unwrap(), "https://a.com/b/c");
}

#[test]
fn refuses_dangerous_addresses() {
    for (url, code) in [
        ("http://github.com/a/b", "unsupported_protocol"),
        ("file:///etc", "unsupported_protocol"),
        ("ssh://git@github.com/a/b", "unsupported_protocol"),
        ("git@github.com:a/b", "unsupported_protocol"),
        ("ext::sh", "unsupported_protocol"),
        ("https://user:pass@github.com/a/b", "credential_in_url"),
        ("https://token@github.com/a/b", "credential_in_url"),
        ("https://github.com/a/b\n--upload-pack=x", "invalid_url"),
        ("https://github.com/a\\b", "invalid_url"),
        ("https://-oProxyCommand=x/a", "invalid_url"),
        ("https://github.com", "invalid_url"),
        ("https:///a/b", "invalid_url"),
        ("https://github.com:port/a", "invalid_url"),
        ("https://github.com:99999/a", "invalid_url"),
        ("https://[::1/a", "invalid_url"),
        ("https://example.com\u{ff0f}evil.com/a", "invalid_url"),
        ("https://github.com/a/b/tree/main", "page_link"),
    ] {
        assert_eq!(validate_url(url).unwrap_err().code, code, "{url}");
    }
}

#[test]
fn only_an_address_looks_remote() {
    for address in ["https://a.com/b", "ext::sh", "git@github.com:a/b"] {
        assert!(looks_remote(address));
    }
    assert!(!looks_remote("../my project"));
}

#[test]
fn names_the_folder_after_the_repository() {
    for url in ["https://GitHub.com/owner/project.git", "https://github.com:443/owner/project.git/"] {
        assert_eq!(report_name(url), "github.com__owner__project");
    }
    assert_ne!(report_name("https://a.com/acme/web-api"), report_name("https://a.com/acme-web/api"));
}

/// Uses the real clone command against a local repository, with `file://` allowed only here.
fn clone(project: &Project, extra: &[(&str, &OsStr)]) -> PathBuf {
    let destination = project.outside().join("copy");
    let url = format!("file://{}", project.root.display());
    let mut command = clone_command(&url, &destination, false).unwrap();
    command.env("GIT_ALLOW_PROTOCOL", "file").envs(extra.iter().copied());
    download(&mut command, &destination, &LIMITS).unwrap();
    destination
}

#[test]
fn runs_no_hook_from_the_persons_template() {
    let project = Project::new();
    project.write("a.txt", "x");
    project.git(&["init", "--quiet"]);
    project.commit_all();
    let (template, proof) = (project.outside().join("template"), project.outside().join("hook-ran"));
    script(&template.join("hooks/post-checkout"), &format!("echo x >> '{}'", proof.display()));
    let option = format!("--template={}", template.display());
    let control = Command::new("git")
        .args(["clone", "--quiet", &option])
        .args([&project.root, &project.outside().join("control")])
        .output();
    assert!(control.unwrap().status.success());
    let before = fs::read(&proof).expect("the control clone should run the hook");
    clone(&project, &[("GIT_TEMPLATE_DIR", template.as_os_str())]);
    assert_eq!(fs::read(&proof).unwrap(), before);
}

#[test]
fn does_not_create_links_to_the_outside() {
    let project = Project::new();
    project.link("outside", &project.outside());
    project.git(&["init", "--quiet"]);
    project.commit_all();
    let copy = clone(&project, &[]).join("outside");
    assert!(copy.exists() && !copy.is_symlink());
}

fn environment(use_my_git: bool) -> HashMap<OsString, Option<OsString>> {
    let command = clone_command("https://a.com/b", &PathBuf::from("copy"), use_my_git).unwrap();
    command.get_envs().map(|(name, value)| (name.to_owned(), value.map(OsStr::to_owned))).collect()
}

#[test]
fn the_first_attempt_finds_no_saved_password() {
    let value = |name: &str, use_my_git| environment(use_my_git).get(OsStr::new(name)).cloned().flatten();
    assert_eq!(value("HOME", false).unwrap(), "/dev/null");
    assert_eq!(value("HOME", true), None);
    assert_eq!(value("GIT_ALLOW_PROTOCOL", false).unwrap(), "https");
}

fn shell(script: &str) -> Command {
    let mut command = Command::new("sh");
    command.args(["-c", script]);
    command
}

fn try_download(project: &Project, script: &str, limits: &Limits) -> Result<()> {
    download(&mut shell(script), &project.root.join("copy"), limits)
}

#[test]
fn stops_a_download_over_a_limit() {
    let project = Project::new();
    project.write("large.txt", "x".repeat(5000));
    let start = Instant::now();
    let small = Limits { bytes: 1000, time: Duration::from_secs(60) };
    assert_eq!(try_download(&project, "sleep 60", &small).unwrap_err().code, "too_large");
    let short = Limits { bytes: 1_000_000, time: Duration::ZERO };
    assert_eq!(try_download(&project, "sleep 60", &short).unwrap_err().code, "download_timeout");
    assert!(start.elapsed() < Duration::from_secs(10), "the process must not stay behind");
}

#[test]
fn a_failed_download_says_why() {
    let project = Project::new();
    let error = try_download(&project, "echo 'no such repository' >&2; exit 1", &LIMITS).unwrap_err();
    assert_eq!((error.code, error.message.as_str()), ("download_failed", "no such repository"));
}

#[test]
fn empty_files_and_folders_too_deep_also_count() {
    let project = Project::new();
    for number in 0..5 {
        project.write(&format!("{number}.txt"), "");
    }
    assert_eq!(folder_size(&project.root).unwrap(), 5 * BYTES_PER_ENTRY);
    project.write("deep/deeper/large.txt", "x".repeat(900));
    assert_eq!(folder_size(&project.root).unwrap(), 8 * BYTES_PER_ENTRY + 900);
    assert_eq!(folder_size(&project.root.join("vanished")).unwrap(), 0);
    let too_deep = unless_it_vanished::<()>(Err(io::Error::from(io::ErrorKind::InvalidFilename)));
    assert_eq!(too_deep.unwrap_err().code, "too_large");
}
