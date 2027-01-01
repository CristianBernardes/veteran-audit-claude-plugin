//! Checks and saves what an auditor or the verifier answered.

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

use regex::Regex;
use serde::Deserialize;
use serde_json::{Map, Value};

use crate::contracts::{Plan, Rating, Ratings};
use crate::errors::{AuditError, Result};
use crate::groups::Pillar;
use crate::sources::files_in;
use crate::workspace::{self, ASSIGNMENTS, FINDINGS, PLAN, VERDICT};

pub const VERIFIER: &str = "verifier";
const REPEATED: &str = ".again-";
const OPTIONAL_LISTS: [&str; 3] = ["strengths", "set_aside", "same_defect"];

static NAME: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^[a-z0-9-]{1,40}$").expect("valid pattern"));

/// Written by a model: nothing in it is trusted before it is checked.
pub type Answer = Map<String, Value>;

/// What one auditor answered, with ratings only for the pillars of its own assignment.
pub struct AuditorAnswer {
    pub content: Answer,
    pub ratings: Ratings,
}

pub fn invalid(message: impl Into<String>) -> AuditError {
    AuditError::new("invalid_answer", message)
}

/// The value, unless it is one of the ways in which a model says that there is nothing.
fn given<'a>(answer: &'a Answer, name: &str) -> Option<&'a Value> {
    answer.get(name).filter(|value| match value {
        Value::Null | Value::Bool(false) => false,
        Value::String(text) => !text.is_empty(),
        Value::Array(items) => !items.is_empty(),
        Value::Object(fields) => !fields.is_empty(),
        Value::Number(number) => number.as_f64() != Some(0.0),
        Value::Bool(true) => true,
    })
}

/// The items of an optional list.
pub fn list<'a>(answer: &'a Answer, name: &str) -> &'a [Value] {
    given(answer, name).and_then(Value::as_array).map_or(&[], Vec::as_slice)
}

/// The answer, with its lists in the expected shape, or an error that says what the agent must fix.
pub fn parse(text: &str, required: &str) -> Result<Answer> {
    let (Some(start), Some(end)) = (text.find('{'), text.rfind('}')) else {
        return Err(invalid("Your answer must be the JSON object described in your instructions."));
    };
    let json = text.get(start..=end).unwrap_or_default();
    let answer: Answer = serde_json::from_str(json)
        .map_err(|error| invalid(format!("Your answer is not valid JSON: {error}. Send only the JSON.")))?;
    let is_list_of_objects = |value: &Value| value.as_array().is_some_and(|items| items.iter().all(Value::is_object));
    if !answer.get(required).is_some_and(is_list_of_objects) {
        return Err(invalid(format!("Your answer needs `{required}`: a list of objects, even if it is empty.")));
    }
    if let Some(name) = OPTIONAL_LISTS.iter().find(|name| given(&answer, name).is_some_and(|value| !value.is_array())) {
        return Err(invalid(format!("`{name}` must be a list, in the format of your instructions.")));
    }
    if given(&answer, "pillars").is_some_and(|value| !value.is_object()) {
        return Err(invalid("`pillars` must be an object with one rating for each pillar."));
    }
    Ok(answer)
}

/// The audit folder that the answer names, and the answer.
pub fn read(text: &str, required: &str) -> Result<(PathBuf, Answer)> {
    let answer = parse(text, required)?;
    let run = answer.get("run").and_then(Value::as_str).and_then(|run| workspace::find(Path::new(run)).ok());
    run.map(|run| (run, answer)).ok_or_else(|| invalid("`run` must be the exact path from your assignment."))
}

pub fn read_file(path: &Path) -> Result<String> {
    let content = fs::read(path).map_err(AuditError::on(path))?;
    let text = String::from_utf8_lossy(&content);
    Ok(text.strip_prefix('\u{feff}').unwrap_or(&text).to_owned())
}

/// Where the answer of an assignment goes.
pub fn place_of(run: &Path, name: &str) -> PathBuf {
    if name == VERIFIER { run.join(VERDICT) } else { run.join(FINDINGS).join(format!("{name}.json")) }
}

/// Where the answer of an assignment goes, after confirming that the assignment exists.
pub fn path_for(run: &Path, name: &str) -> Result<PathBuf> {
    if !NAME.is_match(name) || !run.join(ASSIGNMENTS).join(format!("{name}.md")).is_file() {
        return Err(invalid("`assignment` must be the exact name from your assignment."));
    }
    Ok(place_of(run, name))
}

pub fn required_list(name: &str) -> &'static str {
    if name == VERIFIER { "verdicts" } else { "findings" }
}

pub fn save(run: &Path, name: &str, answer: &Answer) -> Result<PathBuf> {
    let path = path_for(run, name)?;
    workspace::write_json(&path, answer)?;
    Ok(path)
}

/// Save without replacing: an auditor misled by the project could answer in the name of another one.
pub fn add(run: &Path, name: &str, answer: &Answer) -> Result<PathBuf> {
    let path = path_for(run, name)?;
    if name == VERIFIER || !path.exists() {
        return save(run, name, answer);
    }
    if workspace::read_json::<Answer>(&path)? == *answer {
        return Ok(path);
    }
    let prefix = format!("{name}{REPEATED}");
    let earlier = files_in(&run.join(FINDINGS), "json")?;
    let is_ours = |path: &&PathBuf| path.file_name().is_some_and(|name| name.to_string_lossy().starts_with(&prefix));
    let repeated = run.join(FINDINGS).join(format!("{prefix}{}.json", earlier.iter().filter(is_ours).count() + 2));
    workspace::write_json(&repeated, answer)?;
    Ok(repeated)
}

/// Every answer of the auditors. None may rate a pillar that belongs to another one.
pub fn of_auditors(run: &Path, plan: &Plan) -> Result<Vec<AuditorAnswer>> {
    let mut answers = Vec::new();
    for path in files_in(&run.join(FINDINGS), "json")? {
        let stem = path.file_stem().unwrap_or_default().to_string_lossy();
        let name = stem.split(REPEATED).next().unwrap_or_default();
        let own = plan.assignments.iter().find(|assignment| assignment.name == name);
        let content = parse(&read_file(&path)?, required_list(name))?;
        let ratings = given(&content, "pillars").and_then(Value::as_object).into_iter().flatten();
        let ratings = ratings
            .filter_map(|(pillar, rating)| {
                let pillar = Pillar::from_value(&Value::from(pillar.as_str()))?;
                own.filter(|assignment| assignment.pillars.contains(&pillar))?;
                Some((pillar, Rating::deserialize(rating).ok()?))
            })
            .collect();
        answers.push(AuditorAnswer { content, ratings });
    }
    Ok(answers)
}

/// The verdicts, or None when the verifier delivered none.
pub fn of_verifier(run: &Path) -> Result<Option<Answer>> {
    let path = run.join(VERDICT);
    if path.is_file() { parse(&read_file(&path)?, required_list(VERIFIER)).map(Some) } else { Ok(None) }
}

/// The auditors that did not deliver.
pub fn missing(run: &Path) -> Result<Vec<String>> {
    let plan: Plan = workspace::read_json(&run.join(PLAN))?;
    let names = plan.assignments.into_iter().map(|assignment| assignment.name);
    Ok(names.filter(|name| !place_of(run, name).is_file()).collect())
}

/// An audit without its readings would look finished and say nothing.
pub fn require(names: &[String], allow_missing: bool) -> Result<()> {
    if names.is_empty() || allow_missing {
        return Ok(());
    }
    Err(AuditError::new(
        "answers_missing",
        format!(
            "Not done yet: {}. Do each one first: read its file in `assignments` and deliver its answer. \
             Only for one that failed twice, repeat this step with --allow-missing.",
            names.join(", ")
        ),
    ))
}
