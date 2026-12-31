import json
import unittest

from consolidate import consolidate
from tests.support import FAKE_GITHUB_TOKEN, FolderTest


def finding(**changes):
    return {
        "pillar": "security", "severity": "high", "file": "app.py", "line": 2,
        "title": "Problem", "reason": "Because", **changes,
    }  # fmt: skip


def sarif(tool, results, rules=()):
    return {"runs": [{"tool": {"driver": {"name": tool, "rules": list(rules)}}, "results": results}]}


def sarif_result(uri, line=None, **extra):
    region = {"region": {"startLine": line}} if line else {}
    place = {"physicalLocation": {"artifactLocation": {"uri": uri}, **region}}
    return {"ruleId": "rule", "message": {"text": "message"}, "locations": [place], **extra}


class ConsolidateTest(FolderTest):
    def setUp(self):
        super().setUp()
        self.write("app.py", "one\ntwo\nthree\nfour\nfive\nsix")
        self.number = 0

    def run_with(self, *contents):
        paths = []
        for suffix, content in contents:
            self.number += 1
            path = self.root.parent / f"source{self.number}{suffix}"
            text = "\n".join(map(json.dumps, content)) if suffix == ".jsonl" else json.dumps(content)
            path.write_text(text, encoding="utf-8")
            paths.append(path)
        return consolidate(self.root, paths)

    def reasons(self, *findings):
        return [item["reason"] for item in self.run_with((".json", list(findings)))["rejected"]]

    def test_rejects_evidence_that_does_not_exist(self):
        (self.root.parent / "outside.py").write_text("x\n")
        self.assertEqual(
            self.reasons(
                finding(line=7),
                finding(line=0),
                finding(line=True),
                finding(line=None),
                finding(line=None, whole_file=True),
                finding(file="missing.py"),
                finding(file="../outside.py", line=1),
                finding(file=str(self.root.parent / "outside.py"), line=1),
                finding(reason=" "),
                finding(severity="urgent"),
                finding(pillar="luck"),
                "text",
            ),
            ["line_not_found"] * 5
            + ["file_not_found"] * 3
            + ["no_explanation", "unknown_severity", "unknown_pillar", "not_an_object"],
        )

    def test_accepts_the_last_line_without_a_line_break(self):
        self.assertEqual(self.reasons(finding(line=6)), [])

    def test_merges_the_same_weakness_from_two_sources(self):
        plugin = {
            "severity": "CRITICAL", "file": "app.py", "line": 3, "title": "SQL injection",
            "description": "d", "exploit_scenario": "s", "recommendation": "f", "cwe_id": "CWE-89",
        }  # fmt: skip
        result = self.run_with((".json", [finding(cwe="CWE-89")]), (".jsonl", [plugin]))
        self.assertEqual(len(result["findings"]), 1)
        merged = result["findings"][0]
        self.assertEqual((merged["severity"], merged["title"]), ("critical", "SQL injection"))
        self.assertEqual(merged["sources"], ["claude-security", "source1"])

    def test_never_merges_different_defects_on_the_same_line(self):
        injection = finding(title="Command injection", cwe="CWE-78")
        timeout = finding(title="No timeout", pillar="error-handling")
        result = self.run_with((".json", [injection]), (".json", [timeout]))
        self.assertEqual(len(result["findings"]), 2)
        self.assertEqual(result["possible_duplicates"], [["V1", "V2"]])

    def test_keeps_two_defects_that_one_source_told_apart(self):
        first, second = finding(line=2, cwe="CWE-89"), finding(line=3, cwe="CWE-89", title="Other")
        self.assertEqual(len(self.run_with((".json", [first, second]))["findings"]), 2)

    def test_style_never_competes_with_security(self):
        result = self.run_with((".json", [finding(pillar="readability", severity="critical")]))
        self.assertEqual(result["findings"][0]["severity"], "medium")

    def test_no_secret_reaches_the_result(self):
        leak = finding(reason=f"Found {FAKE_GITHUB_TOKEN}", scenario='password="abcdef"')
        scanner = sarif("gitleaks", [sarif_result("app.py", 5, message={"text": "secret is plain-secret-value"})])
        text = json.dumps(self.run_with((".json", [leak]), (".sarif", scanner)))
        for secret in (FAKE_GITHUB_TOKEN, "abcdef", "plain-secret-value"):
            self.assertNotIn(secret, text)
        self.assertIn("CWE-798", text)

    def test_reads_sarif(self):
        self.write("my folder/lock.json", "{}")
        rules = [{"id": "rule", "properties": {"security-severity": "9.8", "tags": ["CWE-0079: XSS"]}}]
        results = [
            sarif_result("app.py", 1),
            sarif_result((self.root / "my folder" / "lock.json").as_uri()),
            sarif_result("app.py", 4, suppressions=[{"kind": "inSource"}]),
        ]
        found = self.run_with((".sarif", sarif("Semgrep OSS", results, rules)))["findings"]
        places = [(item["file"], item["line"]) for item in found]
        self.assertEqual(places, [("app.py", 1), ("my folder/lock.json", None)])
        self.assertEqual((found[0]["severity"], found[0]["cwe"]), ("critical", "CWE-79"))

    def test_a_broken_source_is_an_error_and_not_an_empty_result(self):
        broken = self.root.parent / "broken.json"
        broken.write_text("[{")
        self.assert_refused("invalid_findings", consolidate, self.root, [broken])
        self.assert_refused("unreadable_findings", consolidate, self.root, [self.root.parent / "missing.json"])
        self.assert_refused("invalid_findings", self.run_with, (".sarif", {"runs": [{}]}))
        self.assert_refused("invalid_findings", self.run_with, (".jsonl", [["not", "an", "object"]]))


if __name__ == "__main__":
    unittest.main()
