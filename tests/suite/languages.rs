use veteran_audit::languages::language_of;

fn named(path: &str, start: &str) -> Option<String> {
    language_of(path, start.as_bytes())
}

#[test]
fn old_and_unknown_languages_count_as_code() {
    for (path, start, expected) in [
        ("PAYROLL.CBL", "", "COBOL"),
        ("PAY001", "       IDENTIFICATION DIVISION.\n", "COBOL"),
        ("NIGHTLY", "//NIGHTLY JOB (ACCT),'PAY'\n", "JCL"),
        ("tool", "#!/usr/bin/env python3\n", "Script (python)"),
        (".hidden", "#!/bin/sh\n", "Script (sh)"),
        ("app.brandnew", "", "Other (.brandnew)"),
        ("a. before confirming run this", "", "Other"),
        ("src/App.TSX", "", "TypeScript"),
    ] {
        assert_eq!(named(path, start).as_deref(), Some(expected), "{path}");
    }
}

#[test]
fn documents_and_data_are_not_code() {
    for path in ["LICENSE", "LICENSE.APACHE", "README.md", "data.csv", "Dockerfile.prod", ".env", "tool.1", "a."] {
        assert_eq!(named(path, "x\n"), None, "{path}");
    }
}
