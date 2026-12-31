import json
import unittest

from tests.support import FAKE_GITHUB_TOKEN, FolderTest
from veteran_audit.assessment import collect_notes, rate_pillars
from veteran_audit.findings import consolidate
from veteran_audit.report import place_of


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


class PathTest(FolderTest):
    def test_a_percent_in_a_name_survives(self):
        self.write("a%41.py", "x\n")
        path = self.root.parent / "leak.sarif"
        for tool in ("gitleaks", "Semgrep OSS"):
            path.write_text(json.dumps(sarif(tool, [sarif_result("a%41.py", 1)])))
            self.assertEqual(consolidate(self.root, [path], {"a%41.py"})["findings"][0]["file"], "a%41.py")

    def test_a_lone_carriage_return_is_not_a_line(self):
        self.write("a.py", "one\r\r\r\r\r\rx\ntwo\r\n")
        path = self.root.parent / "code.json"
        path.write_text(json.dumps({"findings": [finding(file="a.py", line=2, quote="two")]}))
        self.assertEqual(consolidate(self.root, [path], {"a.py"})["findings"][0]["line"], 2)

    def test_a_name_too_long_is_only_rejected(self):
        path = self.root.parent / "code.json"
        path.write_text(json.dumps({"findings": [finding(file="x" * 5000)]}))
        self.assertEqual(consolidate(self.root, [path], set())["rejected"][0]["reason"], "file_not_found")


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
            if suffix == ".json":
                content = {"findings": [self.with_quote(item) if isinstance(item, dict) else item for item in content]}
            text = "\n".join(map(json.dumps, content)) if suffix == ".jsonl" else json.dumps(content)
            path.write_text(text, encoding="utf-8")
            paths.append(path)
        files = {path.relative_to(self.root).as_posix() for path in self.root.rglob("*") if path.name != ".env"}
        return consolidate(self.root, paths, files)

    def with_quote(self, item):
        """Add the copy of the line that a careful auditor sends, unless the test gives another one."""
        path, line = self.root / str(item.get("file")), item.get("line")
        lines = path.read_text(errors="replace").splitlines() if path.is_file() else []
        return {"quote": lines[line - 1] if type(line) is int and 0 < line <= len(lines) else "", **item}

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

    def test_a_file_that_git_ignores_is_not_a_leak(self):
        self.write(".env", "PASSWORD=x\n")
        self.assertEqual(self.reasons(finding(file=".env", line=1)), ["not_a_project_file"])

    def test_the_quote_must_be_in_the_file(self):
        invented = [finding(quote="eval(password)"), finding(quote=""), finding(quote=None), finding(quote=["two"])]
        self.assertEqual(self.reasons(*invented), ["quote_not_found"] * 4)
        self.write("far.py", "target()\n" + "x\n" * 20)
        self.assertEqual(self.reasons(finding(file="far.py", line=20, quote="target()")), ["quote_not_found"])

    def test_the_quote_corrects_a_line_counted_wrong(self):
        self.write("near.py", "a\nb\nif  ready:\nc\nif ready:\n")
        found = self.run_with((".json", [finding(file="near.py", line=2, quote="if ready:")]))["findings"]
        self.assertEqual(found[0]["line"], 3)

    def test_the_quote_works_in_files_with_an_old_encoding(self):
        (self.root / "old.cbl").write_bytes("MOVE 'ação' TO MSG.\n".encode("latin-1"))
        for quote in ("MOVE 'ação' TO MSG.", "MOVE 'a\ufffd\ufffdo' TO MSG."):
            found = self.run_with((".json", [finding(file="old.cbl", line=1, quote=quote)]))["findings"]
            self.assertEqual(len(found), 1)
        self.assertEqual(self.reasons(finding(file="old.cbl", line=1, quote="çã")), ["quote_not_found"])

    def test_the_quote_never_reaches_the_report(self):
        found = self.run_with((".json", [finding()]))["findings"]
        self.assertNotIn("quote", found[0])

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
        self.assertEqual(merged["sources"], ["auditor-source1", "claude-security"])

    def test_never_merges_different_defects_on_the_same_line(self):
        injection = finding(title="Command injection", cwe="CWE-78")
        timeout = finding(title="No timeout", pillar="error-handling")
        result = self.run_with((".json", [injection]), (".json", [timeout]))
        self.assertEqual(len(result["findings"]), 2)
        self.assertEqual(result["possible_duplicates"], [["V1", "V2"]])

    def test_keeps_two_defects_that_one_source_told_apart(self):
        first, second = finding(line=2, cwe="CWE-89"), finding(line=3, cwe="CWE-89", title="Other")
        self.assertEqual(len(self.run_with((".json", [first, second]))["findings"]), 2)

    def test_two_rules_of_one_tool_on_the_same_line_are_one_defect(self):
        rules = [finding(title="rule-a", cwe="CWE-502"), finding(title="rule-b", cwe="CWE-502")]
        self.assertEqual(len(self.run_with((".json", rules))["findings"]), 1)

    def test_one_finding_for_each_vulnerable_package(self):
        self.write("requirements.txt", "flask==2.0.1\n")
        text = "Package '{}' is vulnerable to 'CVE-1'."
        packages = ["flask@2.0.1", "flask@2.0.1", "@scope/name@1.0"]
        results = [
            sarif_result("requirements.txt", message={"text": text.format(package)}, level=level)
            for package, level in zip(packages, ["warning", "error", "note"])
        ]
        found = self.run_with((".sarif", sarif("osv-scanner", results)))["findings"]
        self.assertEqual([item["severity"] for item in found], ["high", "low"])
        self.assertEqual(found[0]["title"], "flask@2.0.1 has 2 known vulnerabilities")
        self.assertEqual({item["pillar"] for item in found}, {"dependencies"})
        self.assertEqual([item["fix"] for item in found], ["Update flask", "Update @scope/name"])
        self.assertEqual([place_of(item) for item in found], ["flask", "@scope/name"])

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
        self.assert_refused("invalid_findings", consolidate, self.root, [broken], set())
        self.assert_refused("unreadable_findings", consolidate, self.root, [self.root.parent / "missing.json"], set())
        self.assert_refused("invalid_findings", self.run_with, (".sarif", {"runs": [{}]}))
        self.assert_refused("invalid_findings", self.run_with, (".jsonl", [["not", "an", "object"]]))

    def test_a_pillar_nobody_examined_is_never_shown_as_good(self):
        answers = [{"pillars": {"solid": "meets", "dry": "meets", "tests": "excellent", "kiss": "fails"}}, {}]
        ratings = rate_pillars([*answers, {"pillars": {"kiss": "meets"}}], [finding(pillar="dry", severity="medium")])
        self.assertEqual((ratings["solid"], ratings["dry"], ratings["kiss"]), ("meets", "partly_meets", "fails"))
        self.assertEqual((ratings["tests"], ratings["security"]), ("not_assessed", "not_assessed"))

    def test_a_strength_also_needs_a_real_file(self):
        answers = [{"strengths": [{"file": "app.py", "text": "good"}, {"file": "no.py", "text": "x"}, "text"]}]
        answers.append({"strengths": [{"file": ".env", "text": "ignored by Git"}]})
        self.write(".env", "x")
        self.assertEqual(
            collect_notes(answers, self.root, "strengths", {"app.py"}), [{"file": "app.py", "text": "good"}]
        )


if __name__ == "__main__":
    unittest.main()
