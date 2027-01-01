use std::fs;
use std::path::PathBuf;

use serde_json::{Value, json};

use crate::support::{Project, hook, merge, program, reply_of};

const AUDITOR: &str = "veteran-audit:auditor";

struct Scene {
    project: Project,
    run: PathBuf,
}

impl Scene {
    fn new() -> Self {
        let project = Project::new();
        project.write("app.py", "x");
        let output = program(&project.outside()).arg("start").arg(&project.root).output().unwrap();
        let run = PathBuf::from(reply_of(&output).unwrap()["run"].as_str().unwrap());
        for name in ["code.md", "verifier.md"] {
            fs::write(run.join("assignments").join(name), "").unwrap();
        }
        Self { project, run }
    }

    fn answer(&self, changes: Value) -> String {
        let mut answer = json!({"run": self.run, "assignment": "code", "findings": []});
        merge(&mut answer, changes);
        answer.to_string()
    }

    fn send(&self, event: &Value) -> Option<Value> {
        reply_of(&hook(&mut program(&self.project.outside()), "collect", &event.to_string()))
    }

    fn hand_back(&self, message: &str, agent: &str) -> Value {
        let reply = self.send(&json!({
            "hook_event_name": "PreToolUse", "agent_type": agent, "tool_input": {"message": message, "other": 1},
        }));
        reply.unwrap()["hookSpecificOutput"].take()
    }

    fn stop(&self, message: &str, again: bool) -> Option<Value> {
        self.send(&json!({
            "hook_event_name": "SubagentStop", "agent_type": AUDITOR,
            "last_assistant_message": message, "stop_hook_active": again,
        }))
    }

    fn saved(&self) -> Vec<Value> {
        let files = fs::read_dir(self.run.join("findings")).unwrap();
        files.map(|file| serde_json::from_slice(&fs::read(file.unwrap().path()).unwrap()).unwrap()).collect()
    }
}

#[test]
fn saves_the_answer_and_delivers_only_a_receipt() {
    let scene = Scene::new();
    let answer = scene.answer(json!({"findings": [{"title": "x"}]}));
    let decision = scene.hand_back(&format!("Here it is:\n```json\n{answer}\n```"), AUDITOR);
    assert_eq!(decision["permissionDecision"], "allow");
    assert_eq!(decision["updatedInput"], json!({"message": "Saved 1 items to code.json.", "other": 1}));
    assert_eq!(scene.saved()[0]["findings"], json!([{"title": "x"}]));
}

#[test]
fn one_answer_never_erases_another() {
    let scene = Scene::new();
    for findings in [json!([{"title": "real"}]), json!([]), json!([])] {
        scene.hand_back(&scene.answer(json!({"findings": findings})), AUDITOR);
    }
    assert!(scene.saved().iter().any(|answer| answer["findings"] == json!([{"title": "real"}])));
}

#[test]
fn the_verifier_has_its_own_file() {
    let scene = Scene::new();
    scene.hand_back(&scene.answer(json!({"verdicts": []})), "veteran-audit:verifier");
    assert!(scene.run.join("verdict.json").is_file());
}

#[test]
fn a_wrong_answer_goes_back_to_the_agent() {
    let scene = Scene::new();
    let long = "x".repeat(5000);
    let wrong = [
        json!({"findings": "none"}),
        json!({"findings": ["text"]}),
        json!({"run": "/tmp"}),
        json!({"run": null}),
        json!({"run": long}),
        json!({"assignment": long}),
        json!({"assignment": "../../code"}),
        json!({"assignment": "missing"}),
        json!({"assignment": null}),
    ];
    let texts = ["no findings".to_owned(), "{\"run\": ".to_owned()];
    for message in texts.into_iter().chain(wrong.into_iter().map(|changes| scene.answer(changes))) {
        assert_eq!(scene.hand_back(&message, AUDITOR)["permissionDecision"], "deny", "{message}");
    }
    assert_eq!(scene.saved().len(), 0);
}

#[test]
fn the_last_message_is_corrected_only_once() {
    let scene = Scene::new();
    assert_eq!(scene.stop("{\"run\": ", false).unwrap()["decision"], "block");
    assert_eq!(scene.stop("{\"run\": ", true), None);
    assert_eq!(scene.stop("Done.", false), None);
    assert_eq!(scene.stop(&scene.answer(json!({})), false), None);
    assert_eq!(scene.saved().len(), 1);
}

#[test]
fn other_agents_are_left_alone() {
    let scene = Scene::new();
    let message = scene.answer(json!({}));
    for agent in [Value::Null, json!("another")] {
        for name in ["PreToolUse", "SubagentStop"] {
            let event = json!({
                "hook_event_name": name, "agent_type": agent,
                "tool_input": {"message": message}, "last_assistant_message": message,
            });
            assert_eq!(scene.send(&event), None);
        }
    }
    assert_eq!(scene.saved().len(), 0);
}
