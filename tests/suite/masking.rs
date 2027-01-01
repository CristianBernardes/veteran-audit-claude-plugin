use std::time::{Duration, Instant};

use veteran_audit::masking::mask;

use crate::support::{fake_aws_key, fake_github_token};

/// Built in pieces so that secret scanners do not mistake the test for a leak.
const KEY: &str = concat!("PRIVATE ", "KEY-----");

#[test]
fn hides_credentials() {
    let secret = "Tr0ub4dor-3";
    for text in [
        format!("password = \"{secret}\""),
        format!("$config['senha'] => '{secret}'"),
        format!("DB_PASSWORD={secret}"),
        format!("\"api_key\": \"{secret}\""),
        format!("contraseña: '{secret}'"),
        format!("postgres://admin:{secret}@db.example.com/shop"),
        format!("-----BEGIN RSA {KEY}\n{secret}\n-----END RSA {KEY}"),
        format!("-----BEGIN {KEY}\n{secret} (cut in the middle)"),
    ] {
        assert!(!mask(&text).contains(secret), "{text}");
    }
}

#[test]
fn hides_known_token_formats_in_running_text() {
    for token in [fake_github_token(), fake_aws_key()] {
        assert!(!mask(&format!("The value {token} is in the code.")).contains(&token));
    }
}

#[test]
fn a_hidden_value_does_not_protect_the_next_one() {
    let masked = mask("password=\"[REDACTED token=\"plain-value\"");
    assert!(!masked.contains("plain-value"), "{masked}");
}

#[test]
fn a_very_long_name_or_password_is_hidden_too() {
    let (name, value) = (format!("token_{}", "x".repeat(200)), "s".repeat(2000));
    assert!(!mask(&format!("{name}=\"{value}\"")).contains(&value));
    assert!(!mask(&format!("https://user:{value}@example.com")).contains(&value));
}

#[test]
fn no_text_makes_it_hang() {
    for text in [
        "pwd".repeat(20_000),
        "x".repeat(60_000),
        "a.b".repeat(20_000),
        "a://:".repeat(12_000),
        "token ".repeat(10_000),
        "token=\"[REDACTED ".repeat(5_000),
    ] {
        let start = Instant::now();
        mask(&text);
        assert!(start.elapsed() < Duration::from_secs(5), "{}", &text[..6]);
    }
}

#[test]
fn keeps_what_locates_the_problem() {
    assert_eq!(mask("DB_PASSWORD=\"abcdef\""), "DB_PASSWORD=\"[REDACTED:value]\"");
}

#[test]
fn leaves_ordinary_text_alone() {
    for text in
        ["The token is never checked in src/auth.py:42", "token = request.headers", "https://example.com/path?page=2"]
    {
        assert_eq!(mask(text), text);
    }
}

#[test]
fn masking_twice_changes_nothing() {
    let once = mask(&format!("token=\"{}\" password=\"abcdef\" SECRET=abcdefgh", fake_github_token()));
    assert_eq!(mask(&once), once);
}
