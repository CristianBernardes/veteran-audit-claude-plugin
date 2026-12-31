"""Runs the optional scanners with our settings, never with those of the audited project."""

from __future__ import annotations

import subprocess
from pathlib import Path

from veteran_audit.contracts import ScannerResult
from veteran_audit.git import environment_for_scanners
from veteran_audit.programs import find_program

SETTINGS = Path(__file__).resolve().parent.parent.parent / "settings"
TIMEOUT_SECONDS = 540
# OSV-Scanner's documented exit code for a project without packages.
NOTHING_TO_SCAN: dict[str, set[int]] = {"osv-scanner": {128}}
FOUND_PROBLEMS: dict[str, set[int]] = {"osv-scanner": {1}}


def command_for(name: str, folder: str, output: str) -> list[str]:
    # `--no-resolve` and `--offline-scan` keep the project from choosing servers for us to contact.
    commands = {
        "gitleaks": [
            "gitleaks", "dir", folder, "--config", str(SETTINGS / "gitleaks.toml"), "--redact", "--no-banner",
            "--ignore-gitleaks-allow", "--exit-code", "0", "--report-format", "sarif", "--report-path", output,
        ],
        "semgrep": [
            "semgrep", "scan", "--config", "p/default", "--metrics", "off", "--disable-version-check", "--quiet",
            "--disable-nosem", "--sarif", "--output", output, folder,
        ],
        "osv-scanner": [
            "osv-scanner", "scan", "source", "--recursive", "--no-resolve",
            "--config", str(SETTINGS / "osv-scanner.toml"), "--format", "sarif", "--output-file", output, folder,
        ],
        "trivy": [
            "trivy", "filesystem", "--scanners", "misconfig", "--config", "", "--ignorefile", "", "--quiet",
            "--disable-telemetry", "--skip-version-check", "--offline-scan",
            "--format", "sarif", "--output", output, folder,
        ],
    }  # fmt: skip
    return commands[name]


def run_scanner(name: str, folder: Path, scans: Path) -> ScannerResult:
    """Run one scanner. A failure becomes a status, because the audit goes on without it."""
    program = find_program(name)
    if program is None:
        return {"name": name, "status": "not_installed"}
    output = scans / f"{name}.sarif"
    try:
        result = subprocess.run(
            [program, *command_for(name, str(folder), str(output))[1:]],
            cwd=scans,  # Some scanners also read settings from the current folder.
            env={**environment_for_scanners(), "SEMGREP_SEND_METRICS": "off"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        output.unlink(missing_ok=True)
        return {"name": name, "status": "timeout"}
    except OSError as error:
        return {"name": name, "status": "failed", "message": str(error)}  # Installed, but broken.
    if result.returncode in NOTHING_TO_SCAN.get(name, set()):
        return {"name": name, "status": "nothing_to_scan"}
    if result.returncode not in {0} | FOUND_PROBLEMS.get(name, set()) or not output.is_file():
        output.unlink(missing_ok=True)
        message = result.stderr.decode("utf-8", errors="replace").strip()[-300:]
        return {"name": name, "status": "failed", "exit_code": result.returncode, "message": message}
    return {"name": name, "status": "done"}
