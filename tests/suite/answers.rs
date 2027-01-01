use std::fs;

use veteran_audit::answers::{parse, path_for};

use crate::support::Project;

/// A model may send anything. It must get a correction to make, never a crash later.
#[test]
fn refuses_an_answer_in_another_format() {
    for text in [
        "no JSON here",
        "} backwards {",
        "{broken}",
        r#"{"findings": {}}"#,
        r#"{"findings": ["text"]}"#,
        r#"{"findings": [], "strengths": 5}"#,
        r#"{"findings": [], "set_aside": "doubt"}"#,
        r#"{"findings": [], "pillars": ["dry"]}"#,
    ] {
        assert_eq!(parse(text, "findings").unwrap_err().code, "invalid_answer", "{text}");
    }
}

#[test]
fn accepts_text_around_the_json_and_missing_extras() {
    for extras in ["", r#", "strengths": null, "set_aside": "", "pillars": []"#] {
        let text = format!("Here:\n```json\n{{\"findings\": []{extras}}}\n```");
        assert!(parse(&text, "findings").is_ok(), "{text}");
    }
}

#[test]
fn the_name_of_an_assignment_cannot_lead_to_another_folder() {
    let project = Project::new();
    project.write("assignments/code.md", "");
    project.write("other.md", "");
    fs::create_dir(project.root.join("findings")).unwrap();
    assert_eq!(path_for(&project.root, "code").unwrap(), project.root.join("findings/code.json"));
    for name in ["../other", "missing", "", "CODE"] {
        assert_eq!(path_for(&project.root, name).unwrap_err().code, "invalid_answer", "{name}");
    }
}
