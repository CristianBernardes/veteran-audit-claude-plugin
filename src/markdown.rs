//! Keeps text that came from the audited project from acting inside the report.

use std::sync::LazyLock;

use regex::{Captures, Regex};

/// Code is shown as it is. Outside it, a remote image contacts a server and a tag or comment can hide findings.
static CODE_OR_ACTIVE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?ms)(?P<code>^```.*?^```|`[^`\n]+`)|!\[|<").expect("valid pattern"));

/// The same Markdown, without images, HTML or comments.
pub fn inert(text: &str) -> String {
    let replace = |found: &Captures| {
        let whole = found.get_match();
        if found.name("code").is_some() {
            return whole.as_str().to_owned();
        }
        if whole.as_str() != "<" {
            return "!\\[".to_owned();
        }
        let opens_a_tag =
            text[whole.end()..].starts_with(|next: char| next.is_ascii_alphabetic() || "/!?".contains(next));
        if opens_a_tag { "&lt;" } else { "<" }.to_owned()
    };
    CODE_OR_ACTIVE.replace_all(text, replace).into_owned()
}

/// A field of a finding, which must not start a section of its own.
pub fn one_line(text: &str) -> String {
    text.split_whitespace().collect::<Vec<_>>().join(" ")
}
