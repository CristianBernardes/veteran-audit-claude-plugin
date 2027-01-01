use std::fs;
use std::path::{Path, PathBuf};

use serde_json::{Value, json};

use crate::support::{Project, hook, program, reply_of};

struct Scene {
    project: Project,
    temporary: PathBuf,
}

impl Scene {
    fn new() -> Self {
        let project = Project::new();
        project.write("src/app.py", "x");
        project.write("src/leak.py", "x");
        fs::write(project.outside().join("private.key"), "x").unwrap();
        let temporary = project.outside().join("temporary");
        fs::create_dir(&temporary).unwrap();
        Self { project, temporary }
    }

    /// Start a real audit, and plan it as if the secret scanner had found one file.
    fn open_audit(&self) -> PathBuf {
        let output = program(&self.temporary).arg("start").arg(&self.project.root).output().unwrap();
        let run = PathBuf::from(reply_of(&output).unwrap()["run"].as_str().unwrap());
        close_in_plan(&run, &["src/leak.py"]);
        run
    }

    fn outside(&self, relative: &str) -> String {
        self.project.outside().join(relative).display().to_string()
    }

    fn event(&self, tool: &str, input: &Value) -> Value {
        json!({
            "tool_name": tool, "cwd": self.project.root, "agent_type": "veteran-audit:auditor", "tool_input": input,
        })
    }

    fn send(&self, event: &Value) -> Option<String> {
        let output = hook(program(&self.temporary).env("HOME", self.project.outside()), "guard", &event.to_string());
        Some(reply_of(&output)?["hookSpecificOutput"]["permissionDecision"].as_str().unwrap().to_owned())
    }

    #[track_caller]
    fn assert(&self, expected: &str, tool: &str, input: &Value) {
        assert_eq!(self.send(&self.event(tool, input)).as_deref(), Some(expected), "{tool} {input}");
    }

    #[track_caller]
    fn assert_read(&self, expected: &str, path: impl AsRef<Path>) {
        self.assert(expected, "Read", &json!({"file_path": path.as_ref()}));
    }
}

fn close_in_plan(run: &Path, files: &[&str]) {
    let plan = json!({"coverage": {"files_with_secrets_not_read": files}});
    fs::write(run.join("plan.json"), plan.to_string()).unwrap();
}

#[test]
fn the_project_and_the_instructions_are_free() {
    let scene = Scene::new();
    let run = scene.open_audit();
    scene.assert_read("allow", "src/app.py");
    scene.assert_read("allow", scene.project.root.join("src/app.py"));
    scene.assert_read("allow", run.join("assignments/code.md"));
    scene.assert_read("allow", run.join("assignments/verifier.md"));
    scene.assert("allow", "Grep", &json!({"pattern": "password"}));
    for pattern in ["**/*.py", "src/{app,leak}.py"] {
        scene.assert("allow", "Glob", &json!({"pattern": pattern}));
    }
}

#[test]
fn everything_else_is_closed() {
    let scene = Scene::new();
    let run = scene.open_audit();
    for path in ["../private.key", "src/../../private.key", &scene.outside("private.key"), "/etc/passwd"] {
        scene.assert_read("deny", path);
    }
    scene.assert_read("deny", run.join("state.json"));
    scene.assert_read("deny", run.join("assignments/../state.json"));
    scene.assert("deny", "Grep", &json!({"pattern": "x", "path": scene.outside("")}));
    for pattern in ["../*.key", "*/../../*.key", "{/etc,src}/*", "{src,../..}/*", "{src, ~}/*", &scene.outside("*.key")]
    {
        scene.assert("deny", "Glob", &json!({"pattern": pattern}));
    }
}

#[test]
fn a_neighbour_with_a_similar_name_is_closed() {
    let scene = Scene::new();
    scene.open_audit();
    fs::create_dir(scene.outside("project-private")).unwrap();
    fs::write(scene.outside("project-private/key"), "x").unwrap();
    scene.assert_read("deny", scene.outside("project-private/key"));
}

#[test]
fn a_link_does_not_open_a_way_out() {
    let scene = Scene::new();
    scene.open_audit();
    scene.project.link("link.txt", &scene.project.outside().join("private.key"));
    scene.project.link("folder", &scene.project.outside());
    scene.assert_read("deny", "link.txt");
    scene.assert_read("deny", "folder/private.key");
}

#[test]
fn two_readings_of_a_path_must_agree() {
    let scene = Scene::new();
    scene.open_audit();
    let root = &scene.project.root;
    fs::create_dir_all(root.join("a/b/c")).unwrap();
    scene.project.link("deep", &root.join("a/b/c"));
    scene.assert_read("deny", format!("{}/deep/../../private.key", root.display()));
    scene.assert("deny", "Grep", &json!({"pattern": "x", "path": "~"}));
    scene.assert("deny", "Glob", &json!({"pattern": "~/*"}));
}

#[test]
fn a_guard_that_fails_closes_the_door() {
    let scene = Scene::new();
    let run = scene.open_audit();
    fs::write(run.join("plan.json"), "[]").unwrap();
    scene.assert_read("deny", "src/app.py");
    close_in_plan(&run, &[]);
    scene.assert_read("allow", "src/app.py");
    scene.assert("deny", "Read", &json!({"file_path": ["src/app.py"]}));
    scene.assert("deny", "Read", &json!("src/app.py"));
    scene.assert_read("deny", "~somebody/key");
    for missing in ["cwd", "tool_name"] {
        let mut event = scene.event("Read", &json!({"file_path": "src/app.py"}));
        event.as_object_mut().unwrap().remove(missing);
        assert_eq!(scene.send(&event).as_deref(), Some("deny"), "without {missing}");
    }
}

#[test]
fn an_event_that_is_not_json_never_blocks_the_session() {
    let scene = Scene::new();
    let output = hook(&mut program(&scene.temporary), "guard", "{");
    assert_eq!((output.status.code(), output.stdout.as_slice()), (Some(1), [].as_slice()));
}

#[test]
fn another_spelling_does_not_open_a_secret() {
    let scene = Scene::new();
    let run = scene.open_audit();
    scene.assert_read("deny", "SRC/Leak.PY");
    close_in_plan(&run, &["caf\u{e9}.env"]);
    scene.assert_read("deny", "cafe\u{301}.env");
}

#[test]
fn a_file_with_a_secret_is_closed() {
    let scene = Scene::new();
    scene.open_audit();
    scene.assert_read("deny", "src/leak.py");
    for path in ["", "src", "src/leak.py"] {
        scene.assert("deny", "Grep", &json!({"pattern": "key", "path": path, "output_mode": "content"}));
        scene.assert("allow", "Grep", &json!({"pattern": "key", "path": path}));
    }
    scene.assert("allow", "Grep", &json!({"pattern": "x", "path": "src/app.py", "output_mode": "content"}));
}

#[test]
fn an_interrupted_audit_does_not_open_a_secret() {
    let scene = Scene::new();
    let runs = [scene.open_audit(), scene.open_audit()];
    for forgotten in &runs {
        close_in_plan(forgotten, &[]);
        scene.assert_read("deny", "src/leak.py");
        close_in_plan(forgotten, &["src/leak.py"]);
    }
}

#[test]
fn records_only_what_was_read() {
    let scene = Scene::new();
    let run = scene.open_audit();
    for path in ["src/app.py", "src/leak.py", "src/missing.py", "src"] {
        scene.send(&scene.event("Read", &json!({"file_path": path})));
    }
    scene.assert("allow", "Grep", &json!({"pattern": "x", "path": "src/app.py"}));
    assert_eq!(fs::read_to_string(run.join("files_read.txt")).unwrap(), "src/app.py\n");
}

#[test]
fn readings_at_the_same_time_are_all_recorded() {
    let scene = Scene::new();
    let run = scene.open_audit();
    let names: Vec<_> = (0..24).map(|number| format!("src/file{number:02}.py")).collect();
    for name in &names {
        scene.project.write(name, "x");
    }
    let scene = &scene;
    std::thread::scope(|scope| {
        for name in &names {
            scope.spawn(move || scene.assert_read("allow", name));
        }
    });
    let log = fs::read_to_string(run.join("files_read.txt")).unwrap();
    let mut read: Vec<_> = log.lines().collect();
    read.sort_unstable();
    assert_eq!(read, names);
}

#[test]
fn only_the_draft_can_be_written_without_a_question() {
    let scene = Scene::new();
    let run = scene.open_audit();
    scene.assert("allow", "Write", &json!({"file_path": run.join("report.md")}));
    for path in [run.join("state.json"), scene.project.root.join("report.md")] {
        assert_eq!(scene.send(&scene.event("Write", &json!({"file_path": path}))), None);
    }
}

#[test]
fn the_persons_settings_decide_without_an_audit_and_for_other_agents() {
    let scene = Scene::new();
    let outside = json!({"file_path": scene.outside("private.key")});
    assert_eq!(scene.send(&scene.event("Read", &outside)), None);
    assert_eq!(scene.send(&scene.event("Write", &json!({"file_path": "report.md"}))), None);
    scene.open_audit();
    for agent in [Value::Null, json!("another")] {
        let mut event = scene.event("Read", &outside);
        event["agent_type"] = agent;
        assert_eq!(scene.send(&event), None);
    }
}
