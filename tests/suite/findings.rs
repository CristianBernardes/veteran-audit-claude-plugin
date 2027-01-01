use std::collections::BTreeSet;
use std::fs;
use std::path::{Path, PathBuf};

use serde_json::{Value, json};
use veteran_audit::answers::AuditorAnswer;
use veteran_audit::assessment::{collect_notes, rate_pillars};
use veteran_audit::contracts::{Merged, Note, Rating, RejectionReason};
use veteran_audit::errors::Result;
use veteran_audit::findings::consolidate;
use veteran_audit::groups::Pillar;
use veteran_audit::severity::Severity;

use crate::support::{Project, fake_github_token, finding as accepted, merge};

/// A finding as an auditor writes it, with a copy of the line that it names.
fn finding(changes: Value) -> Value {
    let mut fields = json!({
        "pillar": "security", "severity": "high", "file": "app.py", "line": 2, "quote": "two",
        "title": "Problem", "reason": "Because",
    });
    merge(&mut fields, changes);
    fields
}

fn project() -> Project {
    let project = Project::new();
    project.write("app.py", "one\ntwo\nthree\nfour\nfive\nsix");
    project
}

fn files(names: &[&str]) -> BTreeSet<String> {
    names.iter().map(ToString::to_string).collect()
}

fn source(project: &Project, name: &str, content: &Value) -> PathBuf {
    let path = project.outside().join(name);
    fs::write(&path, content.to_string()).unwrap();
    path
}

fn auditor(project: &Project, name: &str, findings: &[Value]) -> PathBuf {
    source(project, name, &json!({"findings": findings}))
}

/// Everything that the auditor `code` found, in a project with the files of `names`.
fn merged(project: &Project, names: &[&str], findings: &[Value]) -> Merged {
    consolidate(&project.root, &[auditor(project, "code.json", findings)], &files(names)).unwrap()
}

fn reasons(project: &Project, names: &[&str], findings: &[Value]) -> Vec<RejectionReason> {
    merged(project, names, findings).rejected.iter().map(|rejection| rejection.reason).collect()
}

fn sarif(tool: &str, results: &[Value], rules: &[Value]) -> Value {
    json!({"runs": [{"tool": {"driver": {"name": tool, "rules": rules}}, "results": results}]})
}

fn sarif_result(uri: &str, line: Option<usize>, changes: Value) -> Value {
    let region = line.map(|line| json!({"startLine": line}));
    let place = json!({"physicalLocation": {"artifactLocation": {"uri": uri}, "region": region}});
    let mut fields = json!({"ruleId": "rule", "message": {"text": "message"}, "locations": [place]});
    merge(&mut fields, changes);
    fields
}

#[test]
fn rejects_evidence_that_does_not_exist() {
    use RejectionReason::{FileNotFound, LineNotFound, NoExplanation, NotAnObject, UnknownPillar, UnknownSeverity};
    let project = project();
    let outside = project.outside().join("outside.py");
    fs::write(&outside, "x\n").unwrap();
    for (given, expected) in [
        (finding(json!({"line": 7})), LineNotFound),
        (finding(json!({"line": 0})), LineNotFound),
        (finding(json!({"line": -1})), LineNotFound),
        (finding(json!({"line": true})), LineNotFound),
        (finding(json!({"line": null})), LineNotFound),
        (finding(json!({"line": null, "whole_file": true})), LineNotFound),
        (finding(json!({"file": "missing.py"})), FileNotFound),
        (finding(json!({"file": "../outside.py", "line": 1})), FileNotFound),
        (finding(json!({"file": outside, "line": 1})), FileNotFound),
        (finding(json!({"file": "x".repeat(5000)})), FileNotFound),
        (finding(json!({"file": "app.py\u{0}"})), FileNotFound),
        (finding(json!({"file": ["app.py"]})), FileNotFound),
        (finding(json!({"reason": " "})), NoExplanation),
        (finding(json!({"severity": "urgent"})), UnknownSeverity),
        (finding(json!({"pillar": "luck"})), UnknownPillar),
        (json!("text"), NotAnObject),
    ] {
        assert_eq!(reasons(&project, &["app.py"], std::slice::from_ref(&given)), [expected], "{given}");
    }
}

#[test]
fn a_file_that_git_ignores_is_not_a_leak() {
    let project = project();
    project.write(".env", "PASSWORD=x\n");
    let given = finding(json!({"file": ".env", "line": 1}));
    assert_eq!(reasons(&project, &["app.py"], &[given]), [RejectionReason::NotAProjectFile]);
}

#[test]
fn the_quote_must_be_in_the_file() {
    let project = project();
    project.write("far.py", format!("target()\n{}", "x\n".repeat(20)));
    for invented in [
        finding(json!({"quote": "eval(password)"})),
        finding(json!({"quote": ""})),
        finding(json!({"quote": null})),
        finding(json!({"quote": ["two"]})),
        finding(json!({"file": "far.py", "line": 20, "quote": "target()"})),
    ] {
        assert_eq!(reasons(&project, &["app.py", "far.py"], &[invented]), [RejectionReason::QuoteNotFound]);
    }
}

#[test]
fn the_quote_corrects_a_line_counted_wrong() {
    let project = project();
    project.write("near.py", "a\nb\nif  ready:\nc\nif ready:\n");
    let given = finding(json!({"file": "near.py", "line": 2, "quote": "if ready:\n    go()"}));
    assert_eq!(merged(&project, &["near.py"], &[given]).findings[0].line, Some(3));
}

#[test]
fn the_quote_works_in_files_with_an_old_encoding() {
    let project = project();
    project.write("old.cbl", b"MOVE 'a\xe7\xe3o' TO MSG.\n");
    let quoting = |quote: &str| {
        reasons(&project, &["old.cbl"], &[finding(json!({"file": "old.cbl", "line": 1, "quote": quote}))])
    };
    for quote in ["MOVE 'ação' TO MSG.", "MOVE 'a\u{fffd}\u{fffd}o' TO MSG."] {
        assert_eq!(quoting(quote), []);
    }
    assert_eq!(quoting("çã"), [RejectionReason::QuoteNotFound]);
}

#[test]
fn a_lone_carriage_return_is_not_a_line() {
    let project = project();
    project.write("a.py", "one\r\r\r\r\r\rx\ntwo\r\n");
    assert_eq!(merged(&project, &["a.py"], &[finding(json!({"file": "a.py"}))]).findings[0].line, Some(2));
}

#[test]
fn accepts_the_last_line_without_a_line_break() {
    assert_eq!(reasons(&project(), &["app.py"], &[finding(json!({"line": 6, "quote": "six"}))]), []);
}

#[test]
fn merges_the_same_weakness_from_two_sources() {
    let project = project();
    let plugin = json!({
        "severity": "CRITICAL", "file": "app.py", "line": 3, "title": "SQL injection",
        "description": "d", "exploit_scenario": "s", "recommendation": "f", "cwe_id": "CWE-89",
    });
    let paths = [
        auditor(&project, "code.again-2.json", &[finding(json!({"cwe": "CWE-89"}))]),
        source(&project, "partner.jsonl", &plugin),
    ];
    let result = consolidate(&project.root, &paths, &files(&["app.py"])).unwrap();
    let [merged] = result.findings.as_slice() else { panic!("one defect was expected") };
    assert_eq!((merged.severity, merged.title.as_str()), (Severity::Critical, "SQL injection"));
    assert_eq!(merged.sources, files(&["auditor-code", "claude-security"]));
}

#[test]
fn never_merges_different_defects_on_the_same_line() {
    let result = merged(
        &project(),
        &["app.py"],
        &[
            finding(json!({"title": "Command injection", "cwe": "CWE-78"})),
            finding(json!({"title": "No timeout", "pillar": "error-handling"})),
        ],
    );
    assert_eq!(result.findings.len(), 2);
    assert_eq!(result.possible_duplicates, [["V1".to_owned(), "V2".to_owned()]]);
}

#[test]
fn one_source_tells_two_lines_apart_but_not_two_rules() {
    let (first, other) = (json!({"cwe": "CWE-89"}), json!({"cwe": "CWE-89", "title": "Other"}));
    let mut next_line = other.clone();
    merge(&mut next_line, json!({"line": 3, "quote": "three"}));
    for (second, expected) in [(next_line, 2), (other, 1)] {
        let found = merged(&project(), &["app.py"], &[finding(first.clone()), finding(second)]).findings;
        assert_eq!(found.len(), expected);
    }
}

#[test]
fn one_finding_for_each_vulnerable_package() {
    let project = project();
    project.write("requirements.txt", "flask==2.0.1\n");
    let results =
        [("flask@2.0.1", "warning"), ("flask@2.0.1", "error"), ("@scope/name@1.0", "note")].map(|(package, level)| {
            let text = format!("Package '{package}' is vulnerable to 'CVE-1'.");
            sarif_result("requirements.txt", None, json!({"message": {"text": text}, "level": level}))
        });
    let path = source(&project, "osv-scanner.sarif", &sarif("osv-scanner", &results, &[]));
    let found = consolidate(&project.root, &[path], &files(&["requirements.txt"])).unwrap().findings;
    assert_eq!(found.iter().map(|item| item.severity).collect::<Vec<_>>(), [Severity::High, Severity::Low]);
    assert_eq!(found[0].title, "flask@2.0.1 has 2 known vulnerabilities");
    assert!(found.iter().all(|item| item.pillar == Pillar::Dependencies));
    assert_eq!(
        found.iter().map(|item| item.fix.as_deref().unwrap()).collect::<Vec<_>>(),
        ["Update flask", "Update @scope/name"]
    );
    assert_eq!(found.iter().map(|item| item.package.as_deref().unwrap()).collect::<Vec<_>>(), ["flask", "@scope/name"]);
}

#[test]
fn no_secret_reaches_the_result() {
    let project = project();
    let leak = finding(json!({"reason": format!("Found {}", fake_github_token()), "scenario": "password=\"abcdef\""}));
    let result = sarif_result("app.py", Some(5), json!({"message": {"text": "secret is plain-secret-value"}}));
    let paths = [
        auditor(&project, "code.json", &[leak]),
        source(&project, "gitleaks.sarif", &sarif("gitleaks", &[result], &[])),
    ];
    let text = serde_json::to_string(&consolidate(&project.root, &paths, &files(&["app.py"])).unwrap()).unwrap();
    for secret in [fake_github_token().as_str(), "abcdef", "plain-secret-value", "\"quote\""] {
        assert!(!text.contains(secret), "{secret}");
    }
    assert!(text.contains("CWE-798"));
}

#[test]
fn reads_sarif() {
    let project = project();
    let lock = project.write("my folder/lock.json", "{}");
    let rules = [json!({"id": "a.b.rule", "properties": {"security-severity": "9.8", "tags": ["CWE-0079: XSS"]}})];
    let uri = format!("file://{}", lock.display()).replace(' ', "%20");
    let rule = json!({"ruleId": "a.b.rule"});
    let results = [
        sarif_result("app.py", Some(1), rule.clone()),
        sarif_result(&uri, None, rule),
        sarif_result("app.py", Some(4), json!({"suppressions": [{"kind": "inSource"}]})),
    ];
    let path = source(&project, "semgrep.sarif", &sarif("Semgrep OSS", &results, &rules));
    let found = consolidate(&project.root, &[path], &files(&["app.py", "my folder/lock.json"])).unwrap().findings;
    let places: Vec<_> = found.iter().map(|item| (item.file.as_str(), item.line)).collect();
    assert_eq!(places, [("app.py", Some(1)), ("my folder/lock.json", None)]);
    assert_eq!(
        (found[0].severity, found[0].cwe.as_deref(), found[0].title.as_str()),
        (Severity::Critical, Some("CWE-79"), "rule")
    );
}

#[test]
fn a_percent_in_a_name_survives() {
    let project = project();
    project.write("a%41.py", "x\n");
    project.write("aA.py", "x\n");
    for (tool, expected) in [("gitleaks", "a%41.py"), ("Semgrep OSS", "a%41.py"), ("Trivy", "aA.py")] {
        let path = source(&project, "scan.sarif", &sarif(tool, &[sarif_result("a%41.py", Some(1), json!({}))], &[]));
        let found = consolidate(&project.root, &[path], &files(&["a%41.py", "aA.py"])).unwrap().findings;
        assert_eq!(found[0].file, expected, "{tool}");
    }
}

#[test]
fn a_broken_source_is_an_error_and_not_an_empty_result() {
    let project = project();
    let consolidate_file =
        |path: &Path| -> Result<Merged> { consolidate(&project.root, &[path.to_owned()], &files(&[])) };
    for (name, text, code) in [
        ("broken.json", "[{", "invalid_findings"),
        ("list.json", "[]", "invalid_findings"),
        ("none.json", "{\"findings\": null}", "invalid_findings"),
        ("broken.sarif", "{\"runs\": [{}]}", "invalid_findings"),
        ("broken.jsonl", "[\"not\", \"an\", \"object\"]", "invalid_findings"),
        ("notes.txt", "", "unknown_format"),
    ] {
        let path = project.outside().join(name);
        fs::write(&path, text).unwrap();
        assert_eq!(consolidate_file(&path).unwrap_err().code, code, "{name}");
    }
    assert_eq!(consolidate_file(&project.outside().join("missing.json")).unwrap_err().code, "unreadable_findings");
}

fn answer(content: &Value, ratings: &[(Pillar, Rating)]) -> AuditorAnswer {
    AuditorAnswer { content: content.as_object().unwrap().clone(), ratings: ratings.iter().copied().collect() }
}

#[test]
fn a_pillar_nobody_examined_is_never_shown_as_good() {
    use Rating::{Fails, Meets, NotAssessed, PartlyMeets};
    let answers = [
        answer(&json!({}), &[(Pillar::Solid, Meets), (Pillar::Dry, Meets), (Pillar::Kiss, Fails)]),
        answer(&json!({}), &[(Pillar::Kiss, Meets)]),
    ];
    let defects = [
        accepted(json!({"pillar": "dry", "severity": "medium"})),
        accepted(json!({"pillar": "solid", "severity": "low"})),
    ];
    let ratings = rate_pillars(&answers, &defects);
    for (pillar, expected) in [
        (Pillar::Solid, Meets),
        (Pillar::Dry, PartlyMeets),
        (Pillar::Kiss, Fails),
        (Pillar::Tests, NotAssessed),
        (Pillar::Security, NotAssessed),
    ] {
        assert_eq!(ratings[&pillar], expected);
    }
}

#[test]
fn a_strength_also_needs_a_real_file() {
    let project = project();
    project.write(".env", "x");
    let strengths = json!({"strengths": [
        {"file": "app.py", "text": "good"}, {"file": "no.py", "text": "x"}, "text", {"file": ".env", "text": "ignored"},
    ]});
    let notes = collect_notes(&[answer(&strengths, &[])], &project.root, "strengths", &files(&["app.py"]));
    assert_eq!(notes, [Note { file: "app.py".to_owned(), text: "good".to_owned() }]);
}

#[test]
fn only_a_real_weakness_code_is_kept() {
    let project = project();
    let given = ["CWE-89", "CWE-89: SQL", "`x`"].map(|cwe| finding(json!({"cwe": cwe, "title": cwe})));
    let kept = merged(&project, &["app.py"], &given).findings;
    let codes: Vec<_> = kept.iter().filter_map(|finding| finding.cwe.as_deref()).collect();
    assert_eq!((kept.len(), codes), (3, vec!["CWE-89"]));
}
