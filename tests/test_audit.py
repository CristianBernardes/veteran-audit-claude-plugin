import json
import subprocess
import sys
import unittest
from pathlib import Path

from tests.support import FolderTest

AUDIT = Path(__file__).resolve().parent.parent / "scripts" / "audit.py"


class AuditFlowTest(FolderTest):
    """Every step as the session runs it, with the agents' answers written by the test."""

    def step(self, *arguments, code=0):
        result = subprocess.run([sys.executable, str(AUDIT), *map(str, arguments)], capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr)
        return json.loads(result.stdout)

    def test_from_the_start_to_the_report(self):
        self.write("src/app.py", "one\ntwo\n")
        self.git("init", "--quiet")
        self.commit_all()
        started = self.step("start", self.root)
        run = Path(started["run"])
        self.addCleanup(lambda: run.exists() and self.step("close", run))
        self.assertTrue(started["report"]["needs_consent"])
        self.assertNotIn("sources", started)

        planned = self.step("plan", run, "--only", "code", "security")
        self.assertEqual([item["name"] for item in planned["assignments"]], ["code", "security"])
        place = {"file": "src/app.py", "line": 2, "quote": "two", "reason": "r"}
        found = [
            {**place, "pillar": "error-handling", "severity": "critical", "title": "Real"},
            {**place, "pillar": "dry", "severity": "high", "title": "False alarm"},
            {**place, "pillar": "dry", "severity": "high", "title": "Invented", "line": 99},
        ]
        doubts = [{"file": "src/app.py", "text": "Is it used?"}]
        (run / "findings" / "code.json").write_text(
            json.dumps({"findings": found, "pillars": {"dry": "meets"}, "set_aside": doubts})
        )

        merged = self.step("merge", run)
        self.assertEqual((merged["to_verify"], len(merged["rejected"])), (2, 1))
        self.assertEqual(merged["missing_answers"], ["security"])
        review = json.loads((run / "review.json").read_text())
        refuted = next(item["id"] for item in review["findings"] if item["title"] == "False alarm")
        (run / "verdict.json").write_text(json.dumps({"verdicts": [{"id": refuted, "verdict": "refuted"}]}))

        (run / "files_read.txt").write_text("src/app.py\nsrc/app.py\n")
        finished = self.step("finish", run)
        self.assertEqual([item["title"] for item in finished["findings"]], ["Real"])
        self.assertEqual((finished["refuted"], finished["rejected"]), (1, 1))
        self.assertEqual(finished["pillars"]["security"], "not_assessed")
        self.assertEqual(finished["coverage"]["missing_answers"], ["security"])
        self.assertEqual(finished["coverage"]["files_read"], 1)
        self.assertEqual(finished["set_aside"], doubts)

        Path(finished["write_report_to"]).write_text("# Report")
        self.assertEqual(self.step("save", run, code=2)["error"], "needs_consent")
        self.step("save", run, "--create")
        self.assertIn("# Report", (self.root / ".docs/SCRATCHPAD.md").read_text())
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.step("close", run)
        self.assertFalse(run.exists())

    def test_a_failed_start_leaves_no_folder_behind(self):
        self.write("notes.txt", "x")
        self.assertEqual(self.step("start", self.root, code=2)["error"], "no_source_code")


if __name__ == "__main__":
    unittest.main()
