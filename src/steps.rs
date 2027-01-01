//! The steps of an audit. Each one receives its options and returns what the session needs to go on.

use std::collections::{BTreeMap, BTreeSet, HashSet};
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::slice;
use std::thread;

use serde::Serialize;
use serde_json::{Value, json};

use crate::answers::{self, VERIFIER};
use crate::contracts::{
    Adapter, Coverage, Depth, FeatureKind, FinalCoverage, Finding, Inventory, Merged, Outcome, Pair, Plan,
    ReadingLimits, RejectionReason, ScanStatus, ScannerResult, State,
};
use crate::errors::{AuditError, Result};
use crate::evidence::locate;
use crate::findings::{self, count_by_severity};
use crate::groups::{Group, Pillar};
use crate::guidance::{Step, next_step};
use crate::paths::{existing_folder, text};
use crate::plan::{self, Options};
use crate::scanners::run_scanner;
use crate::sources::{files_in, load};
use crate::tools::Scanner;
use crate::workspace::{
    self, DRAFT, FINDINGS, FINISHED, INVENTORY, MERGED, PLAN, READ_LOG, REPORT, SAVED, SCAN, SCANS, STATE,
};
use crate::{assessment, draft, inventory, report, target, verdict};

/// What the session receives, with the next instruction when its agent needs one.
fn reply(mut content: Value, next: Option<String>) -> Value {
    if let (Some(fields), Some(next)) = (content.as_object_mut(), next) {
        fields.insert("next".to_owned(), Value::from(next));
    }
    content
}

fn to_value(data: &impl Serialize) -> Result<Value> {
    serde_json::to_value(data).map_err(|error| AuditError::new("system_error", error.to_string()))
}

/// Prepare the target and describe it.
pub fn start(address: &str, plugin: &str, use_my_git: bool) -> Result<Value> {
    let local = if target::looks_remote(address) { None } else { Some(existing_folder(address)?) };
    let run = workspace::create()?;
    let started = describe_target(&run, address, local, Adapter::detect(plugin), use_my_git);
    if started.is_err() {
        workspace::close(&run)?;
    }
    started
}

fn describe_target(
    run: &Path,
    address: &str,
    local: Option<PathBuf>,
    adapter: Adapter,
    use_my_git: bool,
) -> Result<Value> {
    let (folder, report_root, report_name) = if let Some(folder) = local {
        (folder.clone(), folder, None)
    } else {
        let copy = run.join("repository");
        target::fetch(address, &copy, use_my_git)?;
        // The report of a downloaded repository stays with the person, not in the temporary copy.
        let here = env::current_dir().map_err(AuditError::on(Path::new(".")))?;
        (copy, here, Some(target::report_name(address)))
    };
    let description = inventory::inspect(&folder)?;
    let state = State { project: text(&folder), report_root: text(&report_root), report_name, adapter };
    let place = report::place_for(&state.report_root, state.report_name.as_deref())?;
    workspace::write_json(&run.join(STATE), &state)?;
    workspace::write_json(&run.join(INVENTORY), &description)?;

    let counts: BTreeMap<_, _> = description.features.iter().map(|(kind, feature)| (kind, feature.count)).collect();
    let mut shown = json!({"run": text(run)});
    let rest = json!({"features": to_value(&counts)?, "report": to_value(&place)?, "guide": adapter.guide()?});
    for part in [to_value(&description.summary)?, rest] {
        if let (Some(shown), Value::Object(part)) = (shown.as_object_mut(), part) {
            shown.extend(part);
        }
    }
    Ok(shown)
}

/// What the person chose for the audit.
pub struct Choices {
    pub depth: Depth,
    pub only: Vec<Group>,
    pub small: bool,
    pub partner: bool,
}

/// Look for secrets first, so that no auditor reads a file that has one, then assign the files.
pub fn make_plan(run: &Path, choices: Choices) -> Result<Value> {
    let description: Inventory = workspace::read_json(&run.join(INVENTORY))?;
    let adapter = Adapter::in_use(run)?;
    let (secret_scan, secret_files) = find_secrets(run, Path::new(&description.summary.path))?;
    let Choices { depth, only, small, partner } = choices;
    let options = Options { depth, only, partner_does_security: partner, excluded: secret_files, adapter, small };
    let assignments = plan::make_plan(run, &description, &options)?;
    let exclusions = description.features.into_iter().find(|(kind, _)| *kind == FeatureKind::ScannerExclusions);
    let plan = Plan {
        coverage: Coverage {
            depth,
            source_files: description.summary.source_files,
            files_planned: assignments.files_planned,
            files_with_secrets_not_read: options.excluded,
            scanners: vec![secret_scan],
            reading_limits: if adapter.has_hooks() { ReadingLimits::Enforced } else { ReadingLimits::OnlyRequested },
            excluded_by_the_project: exclusions.map(|(_, feature)| feature.examples).unwrap_or_default(),
            left_out: description.summary.skipped,
            too_many_files: description.summary.truncated,
        },
        files_planned: assignments.files_planned,
        assignments: assignments.list,
    };
    workspace::write_json(&run.join(PLAN), &plan)?;
    let mut shown = to_value(&plan)?;
    for assignment in shown["assignments"].as_array_mut().into_iter().flatten() {
        // The session does not need them, and every word it reads costs tokens.
        assignment.as_object_mut().and_then(|fields| fields.shift_remove("pillars"));
    }
    Ok(reply(shown, next_step(run, Step::Plan)?))
}

fn find_secrets(run: &Path, project: &Path) -> Result<(ScannerResult, BTreeSet<String>)> {
    let scans = run.join(SCANS);
    let result = run_scanner(Scanner::Gitleaks, project, &scans)?;
    let mut files = BTreeSet::new();
    if result.status == ScanStatus::Done {
        for found in load(&scans.join(format!("{}.sarif", Scanner::Gitleaks.name())))? {
            files.extend(found.fields["file"].as_str().and_then(|file| locate(project, file)));
        }
    }
    Ok((result, files))
}

/// Run the slower scanners, while the auditors read.
pub fn scan(run: &Path) -> Result<Value> {
    let description: Inventory = workspace::read_json(&run.join(INVENTORY))?;
    let (project, scans) = (Path::new(&description.summary.path), &run.join(SCANS));
    let others = Scanner::ALL.into_iter().filter(|scanner| *scanner != Scanner::Gitleaks);
    let results: Vec<ScannerResult> = thread::scope(|scope| {
        let started: Vec<_> = others.map(|scanner| scope.spawn(move || run_scanner(scanner, project, scans))).collect();
        let failed = |_| Err(AuditError::new("system_error", "A scanner could not be followed."));
        started.into_iter().map(|scanner| scanner.join().unwrap_or_else(failed)).collect::<Result<_>>()
    })?;
    workspace::write_json(&run.join(SCAN), &results)?;
    Ok(reply(json!({"scanners": to_value(&results)?}), next_step(run, Step::Scan)?))
}

/// Validate the answer that an agent wrote, so that it can correct itself while it remembers the code.
pub fn check(run: &Path, assignment: &str) -> Result<Value> {
    let path = answers::path_for(run, assignment)?;
    if !path.is_file() {
        return Err(answers::invalid(format!("Write your JSON to {} first.", path.display())));
    }
    let (_, answer) = answers::read(&answers::read_file(&path)?, answers::required_list(assignment))?;
    answers::save(run, assignment, &answer)?;
    let rejected = if assignment == VERIFIER { Vec::new() } else { consolidate(run, slice::from_ref(&path))?.rejected };
    if rejected.is_empty() {
        let name = path.file_name().unwrap_or_default().to_string_lossy();
        return Ok(reply(json!({"saved": name}), next_step(run, Step::Check)?));
    }
    let shown: Vec<_> = rejected.iter().map(|item| json!({"position": item.position, "reason": item.reason})).collect();
    let mut answer = json!({"rejected": shown});
    if rejected.iter().any(|item| item.reason == RejectionReason::UnknownPillar) {
        answer["accepted_pillars"] = to_value(&Pillar::all().collect::<Vec<_>>())?;
    }
    Ok(answer)
}

fn consolidate(run: &Path, paths: &[PathBuf]) -> Result<Merged> {
    let description: Inventory = workspace::read_json(&run.join(INVENTORY))?;
    findings::consolidate(&existing_folder(&description.summary.path)?, paths, &description.project_files)
}

/// What the verifier receives: the findings to refute and the pairs that may be one defect.
fn to_verify(plan: &Plan, merged: &Merged) -> (Vec<Finding>, Vec<Pair>) {
    let possible = &merged.possible_duplicates;
    let review = verdict::to_verify(&merged.findings, possible, &plan.coverage.files_with_secrets_not_read);
    let pairs = verdict::pairs_among(&review, possible);
    (review, pairs)
}

/// Join every source and prepare the serious findings for the verifier.
pub fn merge(run: &Path, partner_results: Option<PathBuf>, allow_missing: bool) -> Result<Value> {
    let missing = answers::missing(run)?;
    answers::require(&missing, allow_missing)?;
    let mut paths = files_in(&run.join(FINDINGS), "json")?;
    paths.extend(files_in(&run.join(SCANS), "sarif")?);
    paths.extend(partner_results);
    let merged = consolidate(run, &paths)?;
    workspace::write_json(&run.join(MERGED), &merged)?;
    let (review, pairs) = to_verify(&workspace::read_json(&run.join(PLAN))?, &merged);
    let state: State = workspace::read_json(&run.join(STATE))?;
    let verify_file = plan::write_review(run, &state.project, &review, &pairs, state.adapter)?;
    let shown = json!({
        "totals": to_value(&merged.totals)?,
        "to_verify": review.len(),
        "verify_file": text(&verify_file),
        "missing_answers": missing,
        "rejected": to_value(&merged.rejected)?,
    });
    Ok(reply(shown, next_step(run, Step::Merge { to_verify: review.len() })?))
}

/// What was really covered, now that every agent has finished.
fn final_coverage(run: &Path, mut planned: Coverage, adapter: Adapter) -> Result<FinalCoverage> {
    let scan = run.join(SCAN);
    if scan.is_file() {
        planned.scanners.extend(workspace::read_json::<Vec<ScannerResult>>(&scan)?);
    }
    let log = run.join(READ_LOG);
    let files_read = if !adapter.has_hooks() {
        None // Only the hook records the files that an agent opens.
    } else if log.is_file() {
        let names = fs::read_to_string(&log).map_err(AuditError::on(&log))?;
        Some(names.lines().collect::<HashSet<_>>().len())
    } else {
        planned.reading_limits = ReadingLimits::OnlyRequested; // The hooks never ran.
        Some(0)
    };
    Ok(FinalCoverage { planned, files_read, missing_answers: answers::missing(run)? })
}

/// Apply the verdicts and give the session everything the report needs.
pub fn finish(run: &Path, allow_missing: bool) -> Result<Value> {
    let merged: Merged = workspace::read_json(&run.join(MERGED))?;
    let plan: Plan = workspace::read_json(&run.join(PLAN))?;
    let description: Inventory = workspace::read_json(&run.join(INVENTORY))?;
    let state: State = workspace::read_json(&run.join(STATE))?;
    let verdicts = answers::of_verifier(run)?;
    let (review, pairs) = to_verify(&plan, &merged);
    if verdicts.is_none() && !review.is_empty() {
        answers::require(&[VERIFIER.to_owned()], allow_missing)?;
    }
    let (remaining, refuted) = verdict::apply(merged.findings, &verdicts.unwrap_or_default(), &review, &pairs);
    let given = answers::of_auditors(run, &plan)?;
    let root = existing_folder(&description.summary.path)?;
    let notes = |field| assessment::collect_notes(&given, &root, field, &description.project_files);
    let outcome = Outcome {
        commit: description.summary.commit,
        totals: count_by_severity(&remaining),
        refuted: refuted.len(),
        rejected: merged.rejected.len(),
        pillars: assessment::rate_pillars(&given, &remaining),
        strengths: notes("strengths"),
        set_aside: notes("set_aside"),
        findings: remaining,
        coverage: final_coverage(run, plan.coverage, state.adapter)?,
        write_report_to: text(&run.join(REPORT)),
    };
    workspace::write_json(&run.join(FINISHED), &outcome.findings)?;
    if !state.adapter.has_hooks() {
        let draft = draft::build(&outcome, &state.report_root);
        for name in [DRAFT, REPORT] {
            workspace::write(&run.join(name), &draft)?;
        }
    }
    Ok(reply(to_value(&outcome)?, next_step(run, Step::Finish)?))
}

/// Put the report in the project, once it mentions every finding.
pub fn save(run: &Path, create: bool) -> Result<Value> {
    let state: State = workspace::read_json(&run.join(STATE))?;
    let path = run.join(REPORT);
    if !path.is_file() {
        let message = format!("Write the report to {} first, then repeat this step.", path.display());
        return Err(AuditError::new("step_missing", message));
    }
    let remaining: Vec<Finding> = workspace::read_json(&run.join(FINISHED))?;
    report::require_findings(&path, &remaining)?;
    let saved = report::save(&state.report_root, &path, state.report_name.as_deref(), create)?;
    workspace::write(&run.join(SAVED), "")?;
    Ok(reply(to_value(&saved)?, next_step(run, Step::Save)?))
}

/// Delete the temporary folder, unless it holds a report that nobody kept.
pub fn close(run: &Path, discard: bool) -> Result<Value> {
    if run.join(FINISHED).is_file() && !run.join(SAVED).is_file() && !discard {
        return Err(AuditError::new(
            "report_not_saved",
            "Closing now would delete the report. Run `save` first. Only if the person refused the folder, show them \
             the report and repeat this step with --discard.",
        ));
    }
    Ok(json!({"closed": text(&workspace::close(run)?)}))
}
