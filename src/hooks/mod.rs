//! What Claude Code runs around the tools of our agents.

pub mod collect;
pub mod guard;

use serde_json::{Value, json};

/// The names of our agents, as Claude Code reports them to the hooks.
pub const AUDITOR: &str = "veteran-audit:auditor";
pub const VERIFIER: &str = "veteran-audit:verifier";

fn is_ours(agent: Option<&str>) -> bool {
    matches!(agent, Some(AUDITOR | VERIFIER))
}

/// The decision about a tool, in the format of Claude Code.
fn decide(decision: &str, reason: &str) -> Value {
    json!({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason,
    }})
}
