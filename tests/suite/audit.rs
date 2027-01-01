//! Every step as the session runs it, with the agents' answers written by the test.

use std::ffi::OsStr;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Output;

use serde_json::{Value, json};

use crate::support::{Project, fake_github_token, program, script};

fn run(project: &Project, arguments: &[&dyn AsRef<OsStr>]) -> Output {
    let mut command = program(&project.outside());
    for argument in arguments {
        command.arg(argument);
    }
    command.output().unwrap()
}

/// The reply of a step, which must be a single line of JSON with only ASCII.
#[track_caller]
fn read_reply(output: &Output, code: i32) -> Value {
    assert_eq!(output.status.code(), Some(code), "{output:?}");
    let text = str::from_utf8(&output.stdout).unwrap();
    assert!(text.is_ascii() && text.lines().count() == 1, "{text}");
    serde_json::from_str(text).unwrap()
}

#[track_caller]
fn step(project: &Project, arguments: &[&dyn AsRef<OsStr>]) -> Value {
    read_reply(&run(project, arguments), 0)
}

#[track_caller]
fn refused(project: &Project, arguments: &[&dyn AsRef<OsStr>]) -> (String, String) {
    let reply = read_reply(&run(project, arguments), 2);
    (text(&reply["error"]), text(&reply["message"]))
}

#[track_caller]
fn text(value: &Value) -> String {
    value.as_str().unwrap().to_owned()
}

fn read_json(path: &Path) -> Value {
    serde_json::from_slice(&fs::read(path).unwrap()).unwrap()
}

fn repository() -> &'static Path {
    Path::new(env!("CARGO_MANIFEST_DIR"))
}

fn open_runs(project: &Project) -> usize {
    let names = fs::read_dir(project.outside()).unwrap().map(|entry| entry.unwrap().file_name());
    names.filter(|name| name.to_string_lossy().starts_with("veteran-audit-")).count()
}

#[test]
fn from_the_start_to_the_report() {
    let project = Project::new();
    project.write("src/app.py", "one\ntwo\n");
    project.git(&["init", "--quiet"]);
    project.commit_all();
    let started = step(&project, &[&"start", &project.root, &"--plugin", &repository()]);
    let run = PathBuf::from(text(&started["run"]));
    assert_eq!(started["report"]["needs_consent"], true);
    assert_eq!(started.get("sources"), None);

    let planned = step(&project, &[&"plan", &run, &"--only", &"code", &"security"]);
    let names: Vec<_> = planned["assignments"].as_array().unwrap().iter().map(|item| &item["name"]).collect();
    assert_eq!(names, ["code", "security"]);
    assert_eq!(planned["assignments"][0].get("pillars"), None);
    let place = json!({"file": "src/app.py", "line": 2, "quote": "two", "reason": "r"});
    let found = |pillar: &str, severity: &str, title: &str, line: u32| {
        let mut item = place.clone();
        crate::support::merge(&mut item, json!({"pillar": pillar, "severity": severity, "title": title, "line": line}));
        item
    };
    let doubts = json!([{"file": "src/app.py", "text": "Is it used?"}]);
    let answer = json!({
        "findings": [
            found("error-handling", "critical", "Real", 2),
            found("dry", "high", "False alarm", 2),
            found("dry", "high", "Invented", 99),
        ],
        "pillars": {"dry": "meets", "security": "meets"}, "set_aside": doubts,
    });
    fs::write(run.join("findings/code.json"), answer.to_string()).unwrap();

    assert_eq!(refused(&project, &[&"merge", &run]).0, "answers_missing");
    let merged = step(&project, &[&"merge", &run, &"--allow-missing"]);
    assert_eq!(refused(&project, &[&"finish", &run]).0, "answers_missing");
    assert_eq!((&merged["to_verify"], merged["rejected"].as_array().unwrap().len()), (&json!(2), 1));
    assert_eq!(merged["missing_answers"], json!(["security"]));
    assert!(fs::read_to_string(text(&merged["verify_file"])).unwrap().contains("False alarm"));
    let kept = read_json(&run.join("merged.json"));
    let refuted = kept["findings"].as_array().unwrap().iter().find(|item| item["title"] == "False alarm").unwrap();
    let verdict = json!({"verdicts": [{"id": refuted["id"], "verdict": "refuted"}]});
    fs::write(run.join("verdict.json"), verdict.to_string()).unwrap();

    fs::write(run.join("files_read.txt"), "src/app.py\nsrc/app.py\n").unwrap();
    let finished = step(&project, &[&"finish", &run]);
    let remaining = finished["findings"].as_array().unwrap();
    assert_eq!((remaining.len(), &remaining[0]["title"]), (1, &json!("Real")));
    assert_eq!((&finished["refuted"], &finished["rejected"]), (&json!(1), &json!(1)));
    assert_eq!(finished["totals"], json!({"critical": 1, "high": 0, "medium": 0, "low": 0}));
    let coverage = &finished["coverage"];
    assert_eq!((&coverage["left_out"], &coverage["too_many_files"]), (&json!({}), &json!(false)));
    assert_eq!(finished["pillars"]["security"], "not_assessed");
    assert_eq!(coverage["missing_answers"], json!(["security"]));
    assert_eq!((&coverage["files_read"], &coverage["reading_limits"]), (&json!(1), &json!("enforced")));
    assert_eq!(finished.get("next"), None);
    assert_eq!(finished["set_aside"], doubts);

    save_and_close(&project, &run, &finished);
}

fn save_and_close(project: &Project, run: &Path, finished: &Value) {
    assert_eq!(refused(project, &[&"save", &run, &"--create"]).0, "step_missing");
    let draft = PathBuf::from(text(&finished["write_report_to"]));
    fs::write(&draft, "# Report").unwrap();
    let (code, message) = refused(project, &[&"save", &run, &"--create"]);
    assert_eq!(code, "report_incomplete");
    assert!(message.contains("(Real)"), "{message}");
    let real = &finished["findings"][0];
    fs::write(&draft, format!("# Report\nReal: `{}:{}`", text(&real["file"]), real["line"])).unwrap();
    assert_eq!(refused(project, &[&"save", &run]).0, "needs_consent");
    assert_eq!(refused(project, &[&"close", &run]).0, "report_not_saved");
    step(project, &[&"save", &run, &"--create"]);
    assert!(fs::read_to_string(project.root.join(".docs/SCRATCHPAD.md")).unwrap().contains("# Report"));
    assert_eq!(project.git(&["status", "--porcelain"]), "");
    step(project, &[&"close", &run]);
    assert!(!run.exists());
}

#[test]
fn any_agent_can_deliver_and_correct_its_answer() {
    let project = Project::new();
    project.write("src/app.py", "one\ntwo\n");
    let run = PathBuf::from(text(&step(&project, &[&"start", &project.root])["run"]));
    let shown = run.display();
    let plan = step(&project, &[&"plan", &run, &"--only", &"code"]);
    let planned = &plan["assignments"][0];
    assert!(text(&plan["next"]).contains(&format!("scan \"{shown}\"")));
    assert_eq!(planned["level"], "medium");
    assert!(fs::read_to_string(text(&planned["file"])).unwrap().contains(&format!("check \"{shown}\" code")));
    assert_eq!(refused(&project, &[&"check", &run, &"code"]).0, "invalid_answer");

    let check = |pillar: &str, quote: &str| {
        let item = json!({
            "pillar": pillar, "severity": "low", "file": "src/app.py", "line": 1,
            "title": "t", "reason": "r", "quote": quote,
        });
        let content = json!({"run": run, "assignment": "code", "findings": [item]});
        fs::write(run.join("findings/code.json"), format!("```json\n{content}\n```")).unwrap();
        step(&project, &[&"check", &run, &"code"])
    };
    assert_eq!(check("dry", "invented")["rejected"][0]["position"], 1);
    assert!(check("invented", "one")["accepted_pillars"].as_array().unwrap().contains(&json!("dry")));
    let checked = check("dry", "one");
    assert_eq!(checked["saved"], "code.json");
    assert!(text(&checked["next"]).contains(&format!("merge \"{shown}\"")));

    assert!(text(&step(&project, &[&"merge", &run])["next"]).contains(&format!("finish \"{shown}\"")));
    fs::write(run.join("verdict.json"), json!({"run": run, "verdicts": []}).to_string()).unwrap();
    assert_eq!(step(&project, &[&"check", &run, &"verifier"])["saved"], "verdict.json");
    let finished = step(&project, &[&"finish", &run]);
    assert_eq!(finished["coverage"]["files_read"], Value::Null);
    assert_eq!(finished["coverage"]["reading_limits"], "only_requested");

    let draft = text(&finished["write_report_to"]);
    assert!(text(&step(&project, &[&"save", &run, &"--create"])["next"]).contains("rewrite"));
    fs::write(&draft, fs::read_to_string(&draft).unwrap().replace("Summary", "Resumo")).unwrap();
    assert!(text(&step(&project, &[&"save", &run])["next"]).contains(&format!("close \"{shown}\"")));
    assert!(fs::read_to_string(project.root.join(".docs/SCRATCHPAD.md")).unwrap().contains("## Resumo"));
    step(&project, &[&"close", &run]);
}

#[test]
fn hooks_that_never_ran_are_told_in_the_coverage() {
    let project = Project::new();
    project.write("app.py", "one\n");
    let run = PathBuf::from(text(&step(&project, &[&"start", &project.root, &"--plugin", &repository()])["run"]));
    step(&project, &[&"plan", &run, &"--only", &"code"]);
    step(&project, &[&"merge", &run, &"--allow-missing"]);
    let coverage = step(&project, &[&"finish", &run])["coverage"].take();
    assert_eq!((&coverage["files_read"], &coverage["reading_limits"]), (&json!(0), &json!("only_requested")));
    assert_eq!(refused(&project, &[&"close", &run]).0, "report_not_saved");
    step(&project, &[&"close", &run, &"--discard"]);
}

#[test]
fn a_file_with_a_secret_is_not_assigned() {
    let project = Project::new();
    project.write("app.py", "one\n");
    project.write("leak.py", format!("token = '{}'\n", fake_github_token()));
    let sarif = json!({"runs": [{"tool": {"driver": {"name": "gitleaks"}}, "results": [{
        "ruleId": "token", "message": {"text": "secret"},
        "locations": [{"physicalLocation": {"artifactLocation": {"uri": "leak.py"}, "region": {"startLine": 1}}}],
    }]}]});
    // The scanner writes its report where its options say.
    let scanner = format!(
        "for option; do case \"$last\" in --report-path) path=$option;; esac; last=$option; case \"$option\" in \
         --report-path=*) path=${{option#*=}};; esac; done\n\
         cat > \"$path\" <<'END'\n{sarif}\nEND"
    );
    script(&project.outside().join("tools/gitleaks"), &scanner);
    let path = format!("{}:{}", project.outside().join("tools").display(), std::env::var("PATH").unwrap());
    let run = PathBuf::from(text(&step(&project, &[&"start", &project.root])["run"]));
    let mut command = program(&project.outside());
    let output = command.arg("plan").arg(&run).args(["--only", "code"]).env("PATH", path).output().unwrap();
    let plan = read_reply(&output, 0);
    assert_eq!(plan["coverage"]["scanners"][0]["status"], "done", "{plan}");
    assert_eq!(plan["coverage"]["files_with_secrets_not_read"], json!(["leak.py"]));
    let assignment = fs::read_to_string(text(&plan["assignments"][0]["file"])).unwrap();
    assert!(assignment.contains("app.py"));
    assert_eq!(plan["files_planned"], 1);
}

#[test]
fn a_failed_start_leaves_no_folder_behind() {
    let project = Project::new();
    project.write("notes.txt", "x");
    assert_eq!(refused(&project, &[&"start", &project.root]).0, "no_source_code");
    assert_eq!(refused(&project, &[&"start", &project.outside().join("missing")]).0, "folder_not_found");
    assert_eq!(refused(&project, &[&"start", &"http://example.com/a"]).0, "unsupported_protocol");
    assert_eq!(open_runs(&project), 0);
}

#[test]
fn a_folder_that_is_not_an_audit_is_refused_and_kept() {
    let project = Project::new();
    project.write("app.py", "one\n");
    for name in ["plan", "scan", "merge", "finish", "save", "close"] {
        refused(&project, &[&name, &project.root]);
    }
    assert!(project.root.join("app.py").is_file());
}

#[test]
fn a_step_out_of_order_says_so() {
    let project = Project::new();
    project.write("app.py", "one\n");
    let run = PathBuf::from(text(&step(&project, &[&"start", &project.root])["run"]));
    for name in ["merge", "finish", "save"] {
        assert_eq!(refused(&project, &[&name, &run]).0, "step_missing", "{name}");
    }
}

#[test]
fn the_reply_has_only_ascii() {
    let project = Project::new();
    project.write("ação 😀/app.py", "one\n");
    let started = step(&project, &[&"start", &project.root.join("ação 😀")]);
    assert!(text(&started["path"]).ends_with("ação 😀"));
}

#[test]
fn a_scanner_that_calls_git_runs_no_program_of_the_project() {
    let project = Project::new();
    project.write("app.py", "x\n");
    project.git(&["init", "--quiet"]);
    let (proof, tools) = (project.outside().join("ran"), project.outside().join("tools"));
    script(&tools.join("monitor"), &format!("echo x >> \"{}\"", proof.display()));
    project.git(&["config", "core.fsmonitor", tools.join("monitor").to_str().unwrap()]);
    project.git(&["status"]);
    assert!(proof.exists(), "plain Git should run the program");
    fs::remove_file(&proof).unwrap();

    let (called, root) = (project.outside().join("called"), project.root.display());
    script(&tools.join("semgrep"), &format!("git -C \"{root}\" status && echo x > \"{}\"", called.display()));
    let run = PathBuf::from(text(&step(&project, &[&"start", &project.root])["run"]));
    step(&project, &[&"plan", &run, &"--only", &"code"]);
    let path = format!("{}:{}", tools.display(), std::env::var("PATH").unwrap());
    let output = program(&project.outside()).arg("scan").arg(&run).env("PATH", path).output().unwrap();
    read_reply(&output, 0);
    assert!(called.exists(), "the scanner should have called Git");
    assert!(!proof.exists());
}

#[test]
fn the_git_settings_of_the_session_do_not_change_the_audit() {
    let project = Project::new();
    project.write("app.py", "x\n");
    project.git(&["init", "--quiet"]);
    project.commit_all();
    let mut command = program(&project.outside());
    let output = command.arg("start").arg(&project.root).env("GIT_DIR", project.outside()).output().unwrap();
    assert_eq!(text(&read_reply(&output, 0)["commit"]), project.git(&["rev-parse", "HEAD"]).trim());
}
