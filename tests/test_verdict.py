import unittest

from tests.support import FAKE_GITHUB_TOKEN
from veteran_audit import verdict


def finding(identifier, severity="high", **changes):
    return {
        "id": identifier,
        "severity": severity,
        "pillar": "security",
        "file": "a.py",
        "line": 1,
        "sources": [identifier],
        **changes,
    }


def apply(findings, answer, pairs=()):
    """The usual case: the verifier received every finding."""
    return verdict.apply(findings, answer, findings, list(pairs))


class VerdictTest(unittest.TestCase):
    def test_a_refuted_finding_leaves_the_report(self):
        answer = {"verdicts": [{"id": "V1", "verdict": "refuted", "reason": "r"}, {"id": "V2", "verdict": "confirmed"}]}
        remaining, refuted = apply([finding("V1"), finding("V2")], answer)
        self.assertEqual([item["id"] for item in remaining], ["V2"])
        self.assertEqual([item["id"] for item in refuted], ["V1"])

    def test_a_serious_finding_without_an_answer_is_marked(self):
        remaining, _ = apply([finding("V1"), finding("V2", "low")], {})
        self.assertEqual([item.get("verdict") for item in remaining], ["not_verified", None])

    def test_joins_what_one_correction_solves(self):
        findings = [finding("V1", "medium"), finding("V2", "critical")]
        remaining, _ = apply(findings, {"same_defect": [["V2", "V1"]]}, [["V1", "V2"]])
        self.assertEqual([(item["id"], item["sources"]) for item in remaining], [("V2", ["V1", "V2"])])

    def test_ignores_an_answer_that_makes_no_sense(self):
        answer = {
            "verdicts": [{"id": "V9", "verdict": "refuted"}, {"id": "V1", "verdict": "maybe", "severity": "low"}],
            "same_defect": [["V1", "V9"], ["V1", "V1"], [], [["V1"], "V2"], ["V1", "V3"], 3, "V1"],
        }
        findings = [finding("V1"), finding("V2"), finding("V3", file="other.py")]
        remaining, refuted = apply(findings, answer)
        self.assertEqual([(item["id"], item["severity"]) for item in remaining], [(f"V{n}", "high") for n in (1, 2, 3)])
        self.assertEqual(refuted, [])

    def test_the_verifier_decides_only_what_it_was_asked(self):
        findings = [finding("V1"), finding("V2")]
        answer = {
            "verdicts": [{"id": "V2", "verdict": "refuted"}, {"id": ["V1"], "verdict": ["refuted"]}],
            "same_defect": [["V1", "V2"]],
        }
        remaining, refuted = verdict.apply(findings, answer, findings[:1], [])
        self.assertEqual(([item["id"] for item in remaining], refuted), (["V1", "V2"], []))

    def test_the_verifier_cannot_make_style_serious(self):
        findings = [finding("V1", "low", pillar="kiss"), finding("V2", "low")]
        verdicts = [{"id": name, "verdict": "confirmed", "severity": "critical"} for name in ("V1", "V2")]
        remaining, _ = apply(findings, {"verdicts": verdicts})
        self.assertEqual({item["id"]: item["severity"] for item in remaining}, {"V1": "medium", "V2": "critical"})

    def test_a_published_advisory_needs_no_second_opinion(self):
        advisory = finding("V1", line=None)
        self.assertEqual(verdict.to_verify([advisory], []), [])
        self.assertNotIn("verdict", apply([advisory], {})[0][0])

    def test_no_agent_is_sent_to_a_file_with_a_secret(self):
        findings = [finding("V1"), finding("V2", file="leak.py")]
        self.assertEqual([item["id"] for item in verdict.to_verify(findings, [], {"leak.py"})], ["V1"])

    def test_an_empty_or_secret_answer_is_harmless(self):
        verdicts = [{"id": "V1", "verdict": "confirmed", "reason": f"it has {FAKE_GITHUB_TOKEN}"}]
        remaining, _ = apply([finding("V1")], {"verdicts": verdicts, "same_defect": None})
        self.assertNotIn(FAKE_GITHUB_TOKEN, remaining[0]["verdict_reason"])

    def test_only_serious_or_doubtful_findings_are_verified(self):
        findings = [finding("V1"), finding("V2", "medium"), finding("V3", "low")]
        self.assertEqual([item["id"] for item in verdict.to_verify(findings, [["V1", "V2"]])], ["V1", "V2"])


if __name__ == "__main__":
    unittest.main()
