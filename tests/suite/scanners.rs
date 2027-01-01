use std::os::unix::process::ExitStatusExt;
use std::process::{ExitStatus, Output};

use veteran_audit::contracts::ScanStatus;
use veteran_audit::scanners::interpret;
use veteran_audit::tools::Scanner;

fn finished(code: i32) -> Output {
    Output { status: ExitStatus::from_raw(code << 8), stdout: Vec::new(), stderr: "é".repeat(400).into_bytes() }
}

#[test]
fn only_a_scanner_that_left_its_findings_is_done() {
    for (scanner, code, has_findings, expected) in [
        (Scanner::Gitleaks, 0, true, ScanStatus::Done),
        (Scanner::Gitleaks, 0, false, ScanStatus::Failed),
        (Scanner::Gitleaks, 1, true, ScanStatus::Failed),
        (Scanner::Trivy, 128, true, ScanStatus::Failed),
        (Scanner::OsvScanner, 1, true, ScanStatus::Done),
        (Scanner::OsvScanner, 1, false, ScanStatus::Failed),
        (Scanner::OsvScanner, 128, false, ScanStatus::NothingToScan),
        (Scanner::OsvScanner, 2, true, ScanStatus::Failed),
    ] {
        assert_eq!(interpret(scanner, &finished(code), has_findings).status, expected, "{scanner:?} {code}");
    }
}

#[test]
fn a_failure_keeps_its_code_and_the_end_of_its_message() {
    let result = interpret(Scanner::Semgrep, &finished(7), false);
    assert_eq!((result.exit_code, result.message.unwrap()), (Some(7), "é".repeat(300)));
}
