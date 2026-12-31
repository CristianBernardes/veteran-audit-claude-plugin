"""The optional scanners and how to install each one."""

from __future__ import annotations

from typing import Any

from veteran_audit.programs import find_program

TOOLS = {
    "gitleaks": {
        "purpose": "leaked secrets",
        "Darwin": "brew install gitleaks",
        "Windows": "winget install Gitleaks.Gitleaks",
        "page": "https://github.com/gitleaks/gitleaks#installing",
    },
    "semgrep": {
        "purpose": "insecure code patterns",
        "Darwin": "brew install semgrep",
        "Windows": "pipx install semgrep",
        "Linux": "pipx install semgrep",
        "page": "https://semgrep.dev/docs/getting-started/quickstart",
    },
    "osv-scanner": {
        "purpose": "vulnerable dependencies",
        "Darwin": "brew install osv-scanner",
        "Windows": "winget install Google.OSVScanner",
        "page": "https://google.github.io/osv-scanner/installation/",
    },
    "trivy": {
        "purpose": "container and infrastructure problems",
        "Darwin": "brew install trivy",
        "Windows": "winget install AquaSecurity.Trivy",
        "page": "https://github.com/aquasecurity/trivy#get-trivy",
    },
}


def tool_status(system: str) -> list[dict[str, Any]]:
    status = []
    for name, details in TOOLS.items():
        entry: dict[str, Any] = {
            "name": name,
            "purpose": details["purpose"],
            "installed": find_program(name) is not None,
        }
        if not entry["installed"]:
            entry["install"] = details.get(system)
            entry["page"] = details["page"]
        status.append(entry)
    return status
