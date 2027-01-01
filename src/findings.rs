//! Joins the findings of every source, so that one defect appears once.

use std::collections::BTreeSet;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

use indexmap::IndexMap;
use regex::Regex;

use crate::contracts::{Finding, Merged, Pair, Rejection, Totals};
use crate::errors::Result;
use crate::evidence::{NEARBY_LINES, check};
use crate::groups::Pillar;
use crate::severity::Severity;
use crate::sources::load;

static PACKAGE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"Package '([^']+@[^']+)' is vulnerable").expect("valid pattern"));

fn same_place(first: &Finding, second: &Finding, distance: usize) -> bool {
    first.file == second.file
        && match (first.line, second.line) {
            (Some(first), Some(second)) => first.abs_diff(second) <= distance,
            (first, second) => first == second,
        }
}

/// True only when it is safe to merge without reading the code.
fn is_same_defect(first: &Finding, second: &Finding) -> bool {
    if first.line.is_some() && first.cwe.is_some() && first.cwe == second.cwe {
        // One source that names two nearby lines has told two defects apart.
        let from_different_sources = first.sources.is_disjoint(&second.sources);
        return same_place(first, second, if from_different_sources { NEARBY_LINES } else { 0 });
    }
    first.title == second.title && same_place(first, second, 0)
}

/// Add to `kept` the sources and the details that only the repeated finding has.
pub fn join(kept: &mut Finding, repeated: Finding) {
    kept.sources.extend(repeated.sources);
    kept.scenario = kept.scenario.take().or(repeated.scenario);
    kept.fix = kept.fix.take().or(repeated.fix);
    kept.cwe = kept.cwe.take().or(repeated.cwe);
}

/// The package that a dependency scanner blames, such as `flask@2.0.1`, or None.
fn vulnerable_package(finding: &Finding) -> Option<String> {
    if finding.line.is_some() {
        return None;
    }
    Some(PACKAGE.captures(&finding.reason)?[1].to_owned())
}

/// One finding per vulnerable package, because one update solves all of its advisories.
fn group_packages(findings: Vec<Finding>) -> Vec<Finding> {
    let mut others = Vec::new();
    let mut packages: IndexMap<(String, String), Vec<Finding>> = IndexMap::new();
    for finding in findings {
        match vulnerable_package(&finding) {
            Some(package) => packages.entry((finding.file.clone(), package)).or_default().push(finding),
            None => others.push(finding),
        }
    }
    for ((_, package), advisories) in packages {
        let titles: Vec<_> = advisories.iter().map(|item| item.title.clone()).collect();
        let name = package.rsplit_once('@').map_or(package.as_str(), |(name, _)| name); // An npm scope starts with `@`.
        others.extend(advisories.into_iter().min_by_key(|item| item.severity).map(|worst| Finding {
            pillar: Pillar::Dependencies,
            package: Some(name.to_owned()),
            title: format!("{package} has {} known vulnerabilities", titles.len()),
            reason: titles.join("; "),
            fix: Some(format!("Update {name}")),
            ..worst
        }));
    }
    others
}

/// Join repeated findings, keeping the most severe text and every source.
fn merge(mut findings: Vec<Finding>) -> Vec<Finding> {
    findings.sort_by_key(|finding| finding.severity);
    let mut merged: Vec<Finding> = Vec::new();
    for finding in findings {
        match merged.iter_mut().find(|known| is_same_defect(known, &finding)) {
            Some(known) => join(known, finding),
            None => merged.push(finding),
        }
    }
    merged.sort_by(|first, second| {
        (first.severity, &first.file, first.line).cmp(&(second.severity, &second.file, second.line))
    });
    for (position, finding) in merged.iter_mut().enumerate() {
        finding.id = format!("V{}", position + 1);
    }
    merged
}

/// Different defects can share a line, so these pairs need someone to read the code.
fn pairs_to_review(findings: &[Finding]) -> Vec<Pair> {
    let with_line = || findings.iter().enumerate().filter(|(_, finding)| finding.line.is_some());
    with_line()
        .flat_map(|(position, first)| {
            with_line().skip_while(move |(other, _)| *other <= position).map(move |(_, second)| (first, second))
        })
        .filter(|(first, second)| same_place(first, second, 0))
        .map(|(first, second)| [first.id.clone(), second.id.clone()])
        .collect()
}

pub fn count_by_severity(findings: &[Finding]) -> Totals {
    Severity::ALL.map(|level| (level, findings.iter().filter(|item| item.severity == level).count())).into()
}

/// Check every finding in the files at `paths` and join the ones that are left. `root` is a real path.
pub fn consolidate(root: &Path, paths: &[PathBuf], project_files: &BTreeSet<String>) -> Result<Merged> {
    let (mut accepted, mut rejected) = (Vec::new(), Vec::new());
    for path in paths {
        let source = path.file_name().unwrap_or_default().to_string_lossy();
        for (number, finding) in load(path)?.iter().enumerate() {
            match check(finding, root, project_files) {
                Ok(finding) => accepted.push(finding),
                Err(reason) => {
                    rejected.push(Rejection { source: source.clone().into_owned(), position: number + 1, reason });
                }
            }
        }
    }
    let findings = merge(group_packages(accepted));
    Ok(Merged {
        totals: count_by_severity(&findings),
        possible_duplicates: pairs_to_review(&findings),
        findings,
        rejected,
    })
}
