//! Applies what the verifier concluded about the serious findings.

use std::collections::BTreeSet;

use serde::Deserialize;
use serde_json::Value;

use crate::answers::{Answer, list};
use crate::contracts::{Finding, Pair, Verdict};
use crate::findings::join;
use crate::masking::mask;
use crate::severity::Severity;

/// Findings that a second agent must read: the serious ones and the possible repetitions.
///
/// A published advisory has no line: it is a fact about a version, and there is no code to read.
/// No agent opens a file that holds a secret, so what is in it stays declared as not verified.
pub fn to_verify(findings: &[Finding], pairs: &[Pair], secret_files: &BTreeSet<String>) -> Vec<Finding> {
    let may_repeat = |finding: &Finding| pairs.iter().any(|pair| pair.contains(&finding.id));
    findings
        .iter()
        .filter(|finding| finding.line.is_some() && !secret_files.contains(&finding.file))
        .filter(|finding| finding.severity.is_serious() || may_repeat(finding))
        .cloned()
        .collect()
}

/// The possible repetitions whose two findings the verifier receives.
pub fn pairs_among(findings: &[Finding], pairs: &[Pair]) -> Vec<Pair> {
    pairs.iter().filter(|pair| pair.iter().all(|id| has(findings, id))).cloned().collect()
}

fn has(findings: &[Finding], id: &str) -> bool {
    findings.iter().any(|finding| finding.id == id)
}

/// The findings that remain, the worst first, and the refuted ones.
///
/// The verifier decides only about what it was `asked`: a text in the project could steer it to refute the rest.
pub fn apply(
    mut findings: Vec<Finding>,
    answer: &Answer,
    asked: &[Finding],
    pairs: &[Pair],
) -> (Vec<Finding>, Vec<Finding>) {
    for verdict in list(answer, "verdicts") {
        let id = verdict["id"].as_str().filter(|id| has(asked, id));
        let finding = id.and_then(|id| findings.iter_mut().find(|finding| finding.id == id));
        if let (Some(finding), Some(opinion)) = (finding, opinion_in(verdict)) {
            finding.verdict = Some(opinion);
            finding.verdict_reason = Some(mask(verdict["reason"].as_str().unwrap_or_default()));
            if let Some(severity) = Severity::from_value(&verdict["severity"]) {
                finding.severity = severity.limited_by(finding.pillar);
            }
        }
    }
    let (refuted, mut remaining): (Vec<_>, Vec<_>) =
        findings.into_iter().partition(|finding| finding.verdict == Some(Verdict::Refuted));
    for pair in pairs.iter().filter(|pair| is_said_to_repeat(answer, pair)) {
        merge_pair(&mut remaining, pair);
    }
    for finding in &mut remaining {
        if finding.severity.is_serious() && finding.line.is_some() {
            finding.verdict.get_or_insert(Verdict::NotVerified);
        }
    }
    remaining.sort_by_key(|finding| finding.severity);
    (remaining, refuted)
}

fn opinion_in(verdict: &Value) -> Option<Verdict> {
    Verdict::deserialize(&verdict["verdict"]).ok().filter(|opinion| *opinion != Verdict::NotVerified)
}

fn is_said_to_repeat(answer: &Answer, pair: &Pair) -> bool {
    let names = |value: &Value| value.as_array()?.iter().map(|name| name.as_str().map(str::to_owned)).collect();
    let wanted = BTreeSet::from(pair.clone());
    list(answer, "same_defect").iter().filter_map(names).any(|given: BTreeSet<String>| given == wanted)
}

/// Join the two findings in the more serious one, unless one of them has already left.
fn merge_pair(findings: &mut Vec<Finding>, [first, second]: &Pair) {
    let position = |id: &str| findings.iter().position(|finding| finding.id == id);
    let (Some(first), Some(second)) = (position(first), position(second)) else { return };
    let second_is_worse = findings[second].severity < findings[first].severity;
    let (kept, repeated) = if second_is_worse { (second, first) } else { (first, second) };
    let extra = findings[repeated].clone();
    join(&mut findings[kept], extra);
    findings.remove(repeated);
}
