use std::collections::BTreeSet;

use serde_json::{Value, json};
use veteran_audit::answers::Answer;
use veteran_audit::contracts::{Finding, Pair, Verdict};
use veteran_audit::severity::Severity;
use veteran_audit::verdict;

use crate::support::{fake_github_token, finding, merge};

fn with_id(id: &str, changes: Value) -> Finding {
    let mut fields = json!({"id": id, "sources": [id]});
    merge(&mut fields, changes);
    finding(fields)
}

fn answer(content: Value) -> Answer {
    serde_json::from_value(content).unwrap()
}

fn pair(first: &str, second: &str) -> Pair {
    [first, second].map(str::to_owned)
}

/// The usual case: the verifier received every finding.
fn apply(findings: &[Finding], content: Value, pairs: &[Pair]) -> (Vec<Finding>, Vec<Finding>) {
    verdict::apply(findings.to_vec(), &answer(content), findings, pairs)
}

fn ids(findings: &[Finding]) -> Vec<&str> {
    findings.iter().map(|finding| finding.id.as_str()).collect()
}

#[test]
fn a_refuted_finding_leaves_the_report() {
    let findings = [with_id("V1", json!({})), with_id("V2", json!({}))];
    let verdicts = json!([{"id": "V1", "verdict": "refuted", "reason": "r"}, {"id": "V2", "verdict": "confirmed"}]);
    let (remaining, refuted) = apply(&findings, json!({"verdicts": verdicts}), &[]);
    assert_eq!((ids(&remaining), ids(&refuted)), (vec!["V2"], vec!["V1"]));
}

#[test]
fn a_serious_finding_without_an_answer_is_marked() {
    let findings = [with_id("V1", json!({})), with_id("V2", json!({"severity": "low"}))];
    let (remaining, _) = apply(&findings, json!({}), &[]);
    assert_eq!(remaining.iter().map(|item| item.verdict).collect::<Vec<_>>(), [Some(Verdict::NotVerified), None]);
}

#[test]
fn joins_what_one_correction_solves() {
    let findings = [
        with_id("V1", json!({"severity": "medium", "fix": "do this"})),
        with_id("V2", json!({"severity": "critical"})),
        with_id("V3", json!({"severity": "low"})),
    ];
    let pairs = [pair("V1", "V2"), pair("V1", "V3")];
    let (remaining, _) = apply(&findings, json!({"same_defect": [["V2", "V1"], ["V1", "V3"]]}), &pairs);
    assert_eq!(ids(&remaining), ["V2", "V3"]);
    assert_eq!(remaining[0].sources, BTreeSet::from(pair("V1", "V2")));
    assert_eq!(remaining[0].fix.as_deref(), Some("do this"));
}

#[test]
fn ignores_an_answer_that_makes_no_sense() {
    let content = json!({
        "verdicts": [
            {"id": "V9", "verdict": "refuted"},
            {"id": "V1", "verdict": "maybe", "severity": "low"},
            {"id": "V1", "verdict": "not_verified", "severity": "low"},
        ],
        "same_defect": [["V1", "V9"], ["V1", "V1"], [], [["V1"], "V2"], ["V1", "V3"], 3, "V1"],
    });
    let findings = [with_id("V1", json!({})), with_id("V2", json!({})), with_id("V3", json!({"file": "other.py"}))];
    let (remaining, refuted) = apply(&findings, content, &[pair("V1", "V2")]);
    assert_eq!((ids(&remaining), refuted), (vec!["V1", "V2", "V3"], vec![]));
    assert!(remaining.iter().all(|item| item.severity == Severity::High));
}

#[test]
fn the_verifier_decides_only_what_it_was_asked() {
    let findings = [with_id("V1", json!({})), with_id("V2", json!({}))];
    let content = json!({
        "verdicts": [{"id": "V2", "verdict": "refuted"}, {"id": ["V1"], "verdict": ["refuted"]}],
        "same_defect": [["V1", "V2"]],
    });
    let (remaining, refuted) = verdict::apply(findings.to_vec(), &answer(content), &findings[..1], &[]);
    assert_eq!((ids(&remaining), refuted), (vec!["V1", "V2"], vec![]));
}

#[test]
fn the_verifier_cannot_make_style_serious() {
    let findings =
        [with_id("V1", json!({"severity": "low", "pillar": "kiss"})), with_id("V2", json!({"severity": "low"}))];
    let verdicts = ["V1", "V2"].map(|id| json!({"id": id, "verdict": "confirmed", "severity": "critical"}));
    let (remaining, _) = apply(&findings, json!({"verdicts": verdicts}), &[]);
    let severities: Vec<_> = remaining.iter().map(|item| (item.id.as_str(), item.severity)).collect();
    assert_eq!(severities, [("V2", Severity::Critical), ("V1", Severity::Medium)]);
}

#[test]
fn a_published_advisory_needs_no_second_opinion() {
    let advisory = [with_id("V1", json!({"line": null}))];
    assert_eq!(verdict::to_verify(&advisory, &[], &BTreeSet::new()), []);
    assert_eq!(apply(&advisory, json!({}), &[]).0[0].verdict, None);
}

#[test]
fn no_agent_is_sent_to_a_file_with_a_secret() {
    let findings = [with_id("V1", json!({})), with_id("V2", json!({"file": "leak.py"}))];
    let asked = verdict::to_verify(&findings, &[], &BTreeSet::from(["leak.py".to_owned()]));
    assert_eq!(ids(&asked), ["V1"]);
    assert_eq!(verdict::pairs_among(&asked, &[pair("V1", "V2")]), Vec::<Pair>::new());
}

#[test]
fn an_empty_or_secret_answer_is_harmless() {
    let reason = format!("it has {}", fake_github_token());
    let content = json!({"verdicts": [{"id": "V1", "verdict": "confirmed", "reason": reason}], "same_defect": null});
    let (remaining, _) = apply(&[with_id("V1", json!({}))], content, &[]);
    assert!(!remaining[0].verdict_reason.as_ref().unwrap().contains(&fake_github_token()));
}

#[test]
fn only_serious_or_doubtful_findings_are_verified() {
    let findings = [
        with_id("V1", json!({})),
        with_id("V2", json!({"severity": "medium"})),
        with_id("V3", json!({"severity": "low"})),
    ];
    assert_eq!(ids(&verdict::to_verify(&findings, &[pair("V1", "V2")], &BTreeSet::new())), ["V1", "V2"]);
}
