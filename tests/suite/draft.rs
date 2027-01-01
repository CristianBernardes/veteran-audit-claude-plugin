use serde_json::{Value, json};
use veteran_audit::contracts::Finding;
use veteran_audit::draft;

use crate::support::{coverage, finding, merge};

fn build(findings: &[Finding], changes: Value) -> String {
    let facts = coverage(json!({
        "files_read": null, "missing_answers": [], "excluded_by_the_project": [".gitleaksignore"],
        "scanners": [{"name": "trivy", "status": "not_installed"}], "left_out": {"too_large": 2}, "too_many_files": true,
    }));
    let mut outcome = json!({
        "commit": "abc", "totals": {"critical": 0, "high": findings.len(), "medium": 0, "low": 0},
        "findings": findings, "refuted": 0, "rejected": 0, "pillars": {"error-handling": "partly_meets"},
        "strengths": [], "set_aside": [], "coverage": facts, "write_report_to": "",
    });
    merge(&mut outcome, changes);
    draft::build(&serde_json::from_value(outcome).unwrap(), "/shop")
}

#[test]
fn the_worst_comes_first_and_doubt_is_declared() {
    let text = build(
        &[
            finding(json!({"title": "Minor", "severity": "low"})),
            finding(json!({"title": "Worst", "severity": "critical", "verdict": "uncertain", "cwe": "CWE-89"})),
            finding(json!({"title": "Sure", "severity": "low", "verdict": "confirmed"})),
        ],
        json!({}),
    );
    assert!(text.contains("1. Worst (`a.py:1`)\n2. Minor"));
    assert!(text.contains("**Worst** (`a.py:1`, CWE-89) (uncertain)\n- Reason: Because\n- Sources: auditor-code"));
    assert!(text.contains("**Sure** (`a.py:1`)\n"));
    assert!(text.find("### Critical") < text.find("### Low"));
    assert!(text.contains("| Error handling | Partly meets |"));
}

#[test]
fn never_claims_what_was_not_measured() {
    let text = build(&[], json!({"commit": null}));
    for expected in [
        "read: not recorded",
        "what to ignore: .gitleaksignore",
        "trivy (not installed)",
        "other reasons: 2 too large",
        "more files than the limit",
        "Reading limits: only requested",
        "Commit: none",
        "## Strengths\n\n- None.\n",
    ] {
        assert!(text.contains(expected), "{expected}");
    }
}

#[test]
fn a_title_cannot_open_a_section() {
    assert!(!build(&[finding(json!({"title": "x\n## Fake"}))], json!({})).contains("\n## Fake"));
}

#[test]
fn repeated_remarks_appear_once() {
    let remark = json!({"text": "Clear names", "file": "a.py"});
    assert_eq!(build(&[], json!({"strengths": [remark, remark]})).matches("Clear names").count(), 1);
}
