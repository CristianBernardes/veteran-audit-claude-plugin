import json
import subprocess
import sys
import unittest
from pathlib import Path

from tests.support import FolderTest

AUDIT = Path(__file__).resolve().parent.parent / "skills" / "audit" / "scripts" / "audit.py"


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
        started = self.step("start", self.root, "--plugin", AUDIT.parents[3])
        run = Path(started["run"])
        self.addCleanup(lambda: run.exists() and self.step("close", run, "--discard"))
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
            json.dumps({"findings": found, "pillars": {"dry": "meets", "security": "meets"}, "set_aside": doubts})
        )

        self.assertEqual(self.step("merge", run, code=2)["error"], "answers_missing")
        merged = self.step("merge", run, "--allow-missing")
        self.assertEqual(self.step("finish", run, code=2)["error"], "answers_missing")
        self.assertEqual((merged["to_verify"], len(merged["rejected"])), (2, 1))
        self.assertEqual(merged["missing_answers"], ["security"])
        merged_findings = json.loads((run / "merged.json").read_text())["findings"]
        self.assertIn("False alarm", Path(merged["verify_file"]).read_text())
        refuted = next(item["id"] for item in merged_findings if item["title"] == "False alarm")
        (run / "verdict.json").write_text(json.dumps({"verdicts": [{"id": refuted, "verdict": "refuted"}]}))

        (run / "files_read.txt").write_text("src/app.py\nsrc/app.py\n")
        finished = self.step("finish", run)
        self.assertEqual([item["title"] for item in finished["findings"]], ["Real"])
        self.assertEqual((finished["refuted"], finished["rejected"]), (1, 1))
        self.assertEqual(finished["totals"], {"critical": 1, "high": 0, "medium": 0, "low": 0})
        self.assertEqual((finished["coverage"]["left_out"], finished["coverage"]["too_many_files"]), ({}, False))
        self.assertEqual(finished["pillars"]["security"], "not_assessed")
        self.assertEqual(finished["coverage"]["missing_answers"], ["security"])
        self.assertEqual(finished["coverage"]["files_read"], 1)
        self.assertNotIn("next", finished)
        self.assertEqual(self.step("save", run, "--create", code=2)["error"], "step_missing")
        self.assertEqual(finished["set_aside"], doubts)

        draft = Path(finished["write_report_to"])
        draft.write_text("# Report")
        incomplete = self.step("save", run, "--create", code=2)
        self.assertEqual(incomplete["error"], "report_incomplete")
        self.assertIn("(Real)", incomplete["message"])
        real = finished["findings"][0]
        draft.write_text(f"# Report\nReal: `{real['file']}:{real['line']}`")
        self.assertEqual(self.step("save", run, code=2)["error"], "needs_consent")
        self.assertEqual(self.step("close", run, code=2)["error"], "report_not_saved")
        self.step("save", run, "--create")
        self.assertIn("# Report", (self.root / ".docs/SCRATCHPAD.md").read_text())
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.step("close", run)
        self.assertFalse(run.exists())

    def test_any_agent_can_deliver_and_correct_its_answer(self):
        self.write("src/app.py", "one\ntwo\n")
        run = Path(self.step("start", self.root)["run"])
        self.addCleanup(lambda: run.exists() and self.step("close", run))
        plan = self.step("plan", run, "--only", "code")
        planned = plan["assignments"][0]
        self.assertIn(f'scan "{run}"', plan["next"])
        self.assertEqual(planned["level"], "medium")
        self.assertIn(f'check "{run}" code', Path(planned["file"]).read_text())
        self.assertEqual(self.step("check", run, "code", code=2)["error"], "invalid_answer")

        item = {"pillar": "dry", "severity": "low", "file": "src/app.py", "line": 1, "title": "t", "reason": "r"}
        answer = run / "findings" / "code.json"
        for quote, expected in (("invented", "rejected"), ("one", "saved")):
            content = {"run": str(run), "assignment": "code", "findings": [{**item, "quote": quote}]}
            answer.write_text("```json\n" + json.dumps(content) + "\n```")
            checked = self.step("check", run, "code")
            self.assertIn(expected, checked)
        self.assertIn(f'merge "{run}"', checked["next"])

        content["findings"][0]["pillar"] = "invented"
        answer.write_text(json.dumps(content))
        self.assertIn("dry", self.step("check", run, "code")["accepted_pillars"])
        content["findings"][0]["pillar"] = "dry"
        answer.write_text(json.dumps(content))
        self.step("check", run, "code")

        self.assertIn(f'finish "{run}"', self.step("merge", run)["next"])
        (run / "verdict.json").write_text(json.dumps({"run": str(run), "verdicts": []}))
        self.assertIn("saved", self.step("check", run, "verifier"))
        finished = self.step("finish", run)
        coverage = finished["coverage"]
        self.assertIsNone(coverage["files_read"])

        draft = Path(finished["write_report_to"])
        first = self.step("save", run, "--create")
        self.assertIn("rewrite", first["next"])
        draft.write_text(draft.read_text().replace("Summary", "Resumo"))
        self.assertIn(f'close "{run}"', self.step("save", run)["next"])
        self.assertIn("## Resumo", (self.root / ".docs/SCRATCHPAD.md").read_text())
        self.step("close", run)
        self.assertEqual(coverage["reading_limits"], "only_requested")

    def test_a_failed_start_leaves_no_folder_behind(self):
        self.write("notes.txt", "x")
        self.assertEqual(self.step("start", self.root, code=2)["error"], "no_source_code")


if __name__ == "__main__":
    unittest.main()
