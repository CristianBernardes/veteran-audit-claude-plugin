//! The state of each pillar and the remarks that are not defects.

use std::collections::BTreeSet;
use std::path::Path;

use serde_json::Value;

use crate::answers::{AuditorAnswer, list};
use crate::contracts::{Finding, Note, Rating, Ratings};
use crate::evidence::locate;
use crate::groups::Pillar;
use crate::masking::mask;
use crate::severity::Severity;

/// The state of each pillar. What nobody examined is never shown as good.
pub fn rate_pillars(answers: &[AuditorAnswer], findings: &[Finding]) -> Ratings {
    let mut ratings: Ratings = Pillar::all().map(|pillar| (pillar, Rating::NotAssessed)).collect();
    let opinions = answers.iter().flat_map(|answer| &answer.ratings).map(|(pillar, rating)| (*pillar, *rating));
    let defects = findings.iter().filter(|finding| finding.severity != Severity::Low);
    for (pillar, rating) in opinions.chain(defects.map(|finding| (finding.pillar, Rating::PartlyMeets))) {
        let worst = ratings.entry(pillar).or_insert(rating);
        *worst = rating.max(*worst);
    }
    ratings
}

/// Strengths or doubts, under the same rule as the findings: the file must exist and belong to the project.
pub fn collect_notes(
    answers: &[AuditorAnswer],
    root: &Path,
    field: &str,
    project_files: &BTreeSet<String>,
) -> Vec<Note> {
    let to_note = |item: &Value| {
        let file = locate(root, item.get("file")?.as_str()?).filter(|file| project_files.contains(file))?;
        let text = item.get("text")?.as_str().filter(|text| !text.trim().is_empty())?;
        Some(Note { file, text: mask(text) })
    };
    answers.iter().flat_map(|answer| list(&answer.content, field)).filter_map(to_note).collect()
}
