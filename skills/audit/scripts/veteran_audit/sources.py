"""Reads each findings format and returns findings with the same fields."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

from veteran_audit.contracts import RawFinding
from veteran_audit.errors import AuditError

SARIF_LEVELS = {"error": "high", "warning": "medium", "note": "low", "none": "low"}


def read_json(text: str, name: str) -> Any:
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise AuditError("invalid_findings", f"{name} is not valid JSON: {error}.") from None


def load_auditor(text: str, name: str) -> list[RawFinding]:
    findings = read_json(text, name)["findings"]
    if not isinstance(findings, list):
        raise AuditError("invalid_findings", f"{name} must hold a list of findings.")
    source = f"auditor-{Path(name).stem.split('.')[0]}"
    # An auditor always read the code, so it cannot use `whole_file` to skip the line check.
    ours = {"sources": [source], "whole_file": False, "needs_quote": True}
    return [{**item, **ours} if isinstance(item, dict) else item for item in findings]


def load_claude_security(text: str, name: str) -> list[RawFinding]:
    findings = []
    for line in filter(str.strip, text.splitlines()):
        item = read_json(line, name)
        findings.append(
            {
                "pillar": "security",
                "severity": str(item.get("severity", "")).lower(),
                "file": item.get("file"),
                "line": item.get("line"),
                "title": item.get("title"),
                "reason": item.get("description"),
                "scenario": item.get("exploit_scenario"),
                "fix": item.get("recommendation"),
                "cwe": item.get("cwe_id"),
                "sources": ["claude-security"],
            }
        )
    return findings


def load_sarif(text: str, name: str) -> list[RawFinding]:
    findings = []
    for sarif_run in read_json(text, name).get("runs") or []:
        driver = sarif_run["tool"]["driver"]
        rules = {rule["id"]: rule for rule in driver.get("rules") or []}
        for result in sarif_run.get("results") or []:
            if not result.get("suppressions"):
                findings.append(sarif_finding(result, rules.get(result.get("ruleId"), {}), driver["name"].lower()))
    return findings


def sarif_finding(result: dict[str, Any], rule: dict[str, Any], tool: str) -> RawFinding:
    finds_secrets = "gitleaks" in tool
    location = ((result.get("locations") or [{}])[0]).get("physicalLocation", {})
    rule_text = rule.get("shortDescription", {}).get("text") or result.get("ruleId")
    if "semgrep" in tool:
        rule_text = str(result.get("ruleId")).rsplit(".", 1)[-1]  # Its descriptions only repeat the whole id.
    return {
        "pillar": "security",
        "severity": sarif_severity(result, rule, default="high" if finds_secrets else "medium"),
        "file": sarif_path(
            location.get("artifactLocation", {}).get("uri"), is_plain=finds_secrets or "semgrep" in tool
        ),
        "line": location.get("region", {}).get("startLine"),
        "title": rule_text,
        # The message of a secret scanner may quote the secret.
        "reason": rule_text if finds_secrets else result.get("message", {}).get("text"),
        "cwe": "CWE-798" if finds_secrets else sarif_cwe(rule),
        "sources": [tool],
        "whole_file": "startLine" not in location.get("region", {}),
    }


def sarif_severity(result: dict[str, Any], rule: dict[str, Any], default: str) -> str:
    properties = {**rule.get("properties", {}), **result.get("properties", {})}
    try:
        score = float(properties["security-severity"])
    except (KeyError, TypeError, ValueError):
        level = result.get("level") or rule.get("defaultConfiguration", {}).get("level")
        return SARIF_LEVELS.get(level, default)
    for minimum, severity in ((9, "critical"), (7, "high"), (4, "medium")):
        if score >= minimum:
            return severity
    return "low"


def sarif_path(uri: str | None, is_plain: bool) -> str | None:
    """The path in a finding. Gitleaks and Semgrep write it as it is, so `a%41.py` must not become `aA.py`."""
    if not uri:
        return None
    parts = urlsplit(uri)
    return url2pathname(parts.path) if parts.scheme == "file" else uri if is_plain else unquote(uri)


def sarif_cwe(rule: dict[str, Any]) -> str | None:
    match = re.search(r"CWE-0*(\d+)", json.dumps(rule.get("properties", {})), re.I)
    return f"CWE-{match.group(1)}" if match else None


LOADERS = {".json": load_auditor, ".jsonl": load_claude_security, ".sarif": load_sarif}


def load(source: str | Path) -> list[RawFinding]:
    path = Path(source)
    loader = LOADERS.get(path.suffix.lower())
    if loader is None:
        raise AuditError("unknown_format", f"{path.name}: expected .json, .jsonl or .sarif.")
    try:
        return loader(path.read_text(encoding="utf-8"), path.name)
    except (OSError, UnicodeDecodeError) as error:
        raise AuditError("unreadable_findings", f"{path.name}: {error}") from None
    except (KeyError, TypeError, AttributeError) as error:
        raise AuditError("invalid_findings", f"{path.name} has an unexpected structure: {error!r}.") from None
