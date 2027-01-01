//! Hides credential values in any text before it is shown or saved.
//!
//! Pattern matching is a best effort: it lowers the risk of a leak, it does not remove it.
//! The time of a search grows only with the text, so no text can make it hang.

use std::sync::LazyLock;

use regex::Regex;

static KNOWN_FORMATS: LazyLock<Vec<(Regex, String)>> = LazyLock::new(|| {
    [
        ("private-key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?s:.*?)(?:-----END [A-Z ]*PRIVATE KEY-----|\z)"),
        ("aws-access-key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
        ("github-token", r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
        ("gitlab-token", r"\bglpat-[A-Za-z0-9_-]{16,}"),
        ("slack-token", r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}"),
        ("google-api-key", r"\bAIza[0-9A-Za-z_-]{35}"),
        ("api-key", r"\b(?:sk|rk|pk)[-_][A-Za-z0-9_-]{16,}"),
        ("jwt", r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"),
    ]
    .map(|(name, pattern)| (compile(pattern), format!("[REDACTED:{name}]")))
    .into()
});

/// English, Portuguese and Spanish names, alone or as part of a longer name such as `DB_PASSWORD`.
const SENSITIVE_NAME: &str = r"(?:password|passwd|pwd|senha|contrase(?:n|ñ)a|secret|segredo|token|api[_-]?key|access[_-]?key|private[_-]?key|credential)[\w.-]*";

static URL_PASSWORD: LazyLock<Regex> =
    LazyLock::new(|| compile(r"(?i)(\b[a-z][a-z0-9+.-]{0,20}://[^\s:/@]*:)[^\s@]+@"));

/// A name, what assigns to it, and a value between quotes of the same kind.
static QUOTED_VALUE: LazyLock<Regex> = LazyLock::new(|| {
    let value = r#"[^"'`\n]{4,}"#;
    compile(&format!(
        r#"(?i)({SENSITIVE_NAME}["']?\]?\s{{0,20}}(?:=>|:=|[:=])\s{{0,20}})(?:"{value}"|'{value}'|`{value}`)"#
    ))
});

/// `KEY=value` as in .env files. Code such as `token = request.token` has spaces and is left alone.
static ENV_VALUE: LazyLock<Regex> =
    LazyLock::new(|| compile(&format!(r#"(?i)({SENSITIVE_NAME}=)[^\s"'`=<>(){{}}\[\],;]{{6,}}"#)));

fn compile(pattern: &str) -> Regex {
    Regex::new(pattern).expect("valid pattern")
}

pub fn mask(text: &str) -> String {
    let mut masked = text.to_owned();
    for (pattern, replacement) in KNOWN_FORMATS.iter() {
        masked = pattern.replace_all(&masked, replacement.as_str()).into_owned();
    }
    masked = URL_PASSWORD.replace_all(&masked, "${1}[REDACTED:password]@").into_owned();
    masked = mask_quoted_values(&masked);
    ENV_VALUE.replace_all(&masked, "${1}[REDACTED:value]").into_owned()
}

/// A value that is already hidden keeps its label. The search goes on inside it, where another name may start.
fn mask_quoted_values(text: &str) -> String {
    let mut masked = String::with_capacity(text.len());
    let (mut copied, mut position) = (0, 0);
    while let Some(found) = QUOTED_VALUE.captures_at(text, position) {
        let (whole, name) = (found.get_match(), found.get(1).map_or(0, |name| name.end()));
        let quoted = &text[name..whole.end()];
        if quoted[1..].starts_with("[REDACTED") {
            position = whole.start() + 1; // Every name starts with an ASCII letter.
            continue;
        }
        let quote = &quoted[..1];
        masked.push_str(&text[copied..name]);
        masked.extend([quote, "[REDACTED:value]", quote]);
        (copied, position) = (whole.end(), whole.end());
    }
    masked.push_str(&text[copied..]);
    masked
}
