import unittest

from veteran_audit import draft


def finding(**changes):
    given = {"title": "SQL injection", "severity": "high", "file": "src/app.py", "line": 20, "sources": ["semgrep"]}
    return {**given, **changes}


class DraftTest(unittest.TestCase):
    def build(self, *findings, **changes):
        coverage = {
            "depth": "standard",
            "source_files": 6,
            "files_planned": 9,
            "files_read": None,
            "reading_limits": "only_requested",
            "files_with_secrets_not_read": [],
            "excluded_by_the_project": [".gitleaksignore"],
            "scanners": [{"name": "trivy", "status": "not_installed"}],
            "missing_answers": [],
        }
        result = {"commit": "abc", "findings": list(findings), "refuted": 0, "rejected": 0, "pillars": {"dry": "fails"}}
        return draft.build({**result, "strengths": [], "set_aside": [], "coverage": coverage, **changes}, "/shop")

    def test_the_worst_comes_first_and_doubt_is_declared(self):
        text = self.build(
            finding(title="Minor", severity="low"),
            finding(title="Worst", severity="critical", verdict="uncertain"),
        )
        self.assertIn("1. Worst (`src/app.py:20`)", text)
        self.assertIn("**Worst** (`src/app.py:20`) (uncertain)", text)
        self.assertLess(text.index("### Critical"), text.index("### Low"))

    def test_never_claims_what_was_not_measured(self):
        text = self.build()
        self.assertIn("read: not recorded", text)
        self.assertIn("what to ignore: .gitleaksignore", text)
        self.assertIn("trivy (not installed)", text)

    def test_repeated_remarks_appear_once(self):
        remark = {"text": "Clear names", "file": "a.py"}
        self.assertEqual(self.build(strengths=[remark, dict(remark)]).count("Clear names"), 1)


if __name__ == "__main__":
    unittest.main()
