//! Saves each agent's answer to the audit folder, so the session never rewrites it.
//!
//! An answer arrives in one of two ways: through the `SubagentHandback` tool, before it is delivered,
//! or as the agent's last message, when it stops.

use serde::Deserialize;
use serde_json::{Map, Value, json};

use super::{VERIFIER, decide, is_ours};
use crate::answers;
use crate::errors::Result;

#[derive(Deserialize)]
pub struct Event {
    hook_event_name: String,
    agent_type: Option<String>,
    #[serde(default)]
    tool_input: Map<String, Value>,
    last_assistant_message: Option<String>,
    #[serde(default)]
    stop_hook_active: bool,
}

/// What Claude Code must do about the event, or None when there is nothing to change.
pub fn judge(event: Event) -> Option<Value> {
    let agent = event.agent_type.as_deref().filter(|agent| is_ours(Some(agent)))?;
    match event.hook_event_name.as_str() {
        "PreToolUse" => Some(on_handback(agent, event.tool_input)),
        "SubagentStop" => on_stop(agent, event.last_assistant_message.as_deref()?, event.stop_hook_active),
        _ => None,
    }
}

/// Save the answer and return a receipt.
fn save_answer(text: &str, agent: &str) -> Result<String> {
    let is_verifier = agent == VERIFIER;
    let required = answers::required_list(if is_verifier { answers::VERIFIER } else { "" });
    let (run, answer) = answers::read(text, required)?;
    let assignment = answer.get("assignment").and_then(Value::as_str).unwrap_or_default();
    let name = if is_verifier { answers::VERIFIER } else { assignment };
    let path = answers::add(&run, name, &answer)?;
    let count = answers::list(&answer, required).len();
    Ok(format!("Saved {count} items to {}.", path.file_name().unwrap_or_default().to_string_lossy()))
}

/// Check the answer before delivery, and deliver only a receipt to save the session's tokens.
fn on_handback(agent: &str, mut input: Map<String, Value>) -> Value {
    let message = input.get("message").and_then(Value::as_str).unwrap_or_default();
    match save_answer(message, agent) {
        Ok(receipt) => {
            input.insert("message".to_owned(), Value::from(receipt));
            json!({"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "allow", "updatedInput": input,
            }})
        }
        Err(error) => decide("deny", &error.message),
    }
}

/// Save an answer that came as the last message. Ask for a correction only once.
fn on_stop(agent: &str, message: &str, was_corrected: bool) -> Option<Value> {
    if !message.contains('{') {
        return None; // It was already handed back, or the agent failed and the audit will report the gap.
    }
    let error = save_answer(message, agent).err()?;
    (!was_corrected).then(|| json!({"decision": "block", "reason": error.message}))
}
