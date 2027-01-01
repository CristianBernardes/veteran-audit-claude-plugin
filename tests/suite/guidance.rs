use std::path::Path;

use serde_json::json;
use veteran_audit::contracts::Adapter;
use veteran_audit::guidance::{Step, next_step};

use crate::support::{Project, coverage};

/// An audit with two assignments, for an agent without our plugin.
fn audit(adapter: &str) -> Project {
    let run = Project::new();
    let assignments = ["code", "security"].map(|name| json!({"name": name, "file": "", "pillars": []}));
    let plan = json!({"assignments": assignments, "files_planned": 1, "coverage": coverage(json!({}))});
    run.write("plan.json", plan.to_string());
    let state = json!({"project": "", "report_root": "", "report_name": null, "adapter": adapter});
    run.write("state.json", state.to_string());
    run
}

fn next(run: &Path, step: Step) -> String {
    next_step(run, step).unwrap().unwrap()
}

/// The order an agent without our plugin receives, one step at a time.
#[test]
fn leads_through_every_assignment() {
    let run = audit("any");
    assert!(next(&run.root, Step::Plan).contains(" scan "));
    assert!(next(&run.root, Step::Scan).starts_with("Read the whole file"));
    assert!(next(&run.root, Step::Scan).contains("code.md"));
    run.write("findings/code.json", "{}");
    assert!(next(&run.root, Step::Check).contains("security.md"));
    run.write("findings/security.json", "{}");
    assert!(next(&run.root, Step::Check).contains(" merge "));
    run.write("merged.json", "{}");
    assert!(next(&run.root, Step::Merge { to_verify: 2 }).contains("verifier.md"));
    assert!(next(&run.root, Step::Merge { to_verify: 0 }).contains(" finish "));
    assert!(next(&run.root, Step::Check).contains(" finish "));
    assert!(next(&run.root, Step::Finish).contains(" save "));
}

#[test]
fn the_report_is_translated_only_once() {
    let run = audit("any");
    run.write("draft.md", "# Report");
    run.write("report.md", "# Report");
    assert!(next(&run.root, Step::Save).contains("rewrite"));
    run.write("report.md", "# Relatório");
    assert!(next(&run.root, Step::Save).contains(" close "));
}

#[test]
fn only_the_real_plugin_folder_selects_claude_code() {
    let plugin = Project::new();
    plugin.write("hooks/hooks.json", "{}");
    assert_eq!(Adapter::detect(plugin.root.to_str().unwrap()), Adapter::ClaudeCode);
    for guess in ["", "${CLAUDE_PLUGIN_ROOT}", "claude-code", plugin.root.join("hooks").to_str().unwrap()] {
        assert_eq!(Adapter::detect(guess), Adapter::Any);
    }
}

#[test]
fn the_plugin_already_knows_the_way() {
    assert_eq!(next_step(&audit("claude-code").root, Step::Scan).unwrap(), None);
}
