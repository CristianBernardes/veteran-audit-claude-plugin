use veteran_audit::answers::parse;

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
