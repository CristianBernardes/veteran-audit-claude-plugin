import json
import tempfile
import unittest
from unittest import mock

import collect
from tests.support import FolderTest
from veteran_audit import workspace


class CollectTest(FolderTest):
    def setUp(self):
        super().setUp()
        patch = mock.patch.object(tempfile, "tempdir", str(self.root))
        patch.start()
        self.addCleanup(patch.stop)
        self.run_folder = workspace.create()
        for name in ("code", "verifier"):
            (self.run_folder / "assignments" / f"{name}.md").touch()

    def answer(self, **changes):
        return json.dumps({"run": str(self.run_folder), "assignment": "code", "findings": [], **changes})

    def hand_back(self, message, agent="veteran-audit:auditor"):
        reply = collect.on_handback({"agent_type": agent, "tool_input": {"message": message, "other": 1}})
        return reply["hookSpecificOutput"]

    def stop(self, message, again=False):
        event = {"agent_type": "veteran-audit:auditor", "last_assistant_message": message, "stop_hook_active": again}
        return collect.on_stop(event)

    def test_saves_the_answer_and_delivers_only_a_receipt(self):
        decision = self.hand_back("Here it is:\n```json\n" + self.answer(findings=[{"title": "x"}]) + "\n```")
        self.assertEqual(decision["updatedInput"], {"message": "Saved 1 items to code.json.", "other": 1})
        saved = json.loads((self.run_folder / "findings" / "code.json").read_text())
        self.assertEqual(saved["findings"], [{"title": "x"}])

    def test_one_answer_never_erases_another(self):
        self.hand_back(self.answer(findings=[{"title": "real"}]))
        self.hand_back(self.answer(findings=[]))
        self.hand_back(self.answer(findings=[]))
        saved = sorted((self.run_folder / "findings").iterdir())
        self.assertIn({"title": "real"}, [item for path in saved for item in json.loads(path.read_text())["findings"]])

    def test_the_verifier_has_its_own_file(self):
        self.hand_back(self.answer(verdicts=[]), "veteran-audit:verifier")
        self.assertTrue((self.run_folder / "verdict.json").is_file())

    def test_a_wrong_answer_goes_back_to_the_agent(self):
        for message in (
            "no findings",
            '{"run": ',
            self.answer(findings="none"),
            self.answer(findings=["text"]),
            self.answer(run="/tmp"),
            self.answer(run=None),
            self.answer(run="x" * 5000),
            self.answer(assignment="x" * 5000),
            self.answer(assignment="../../code"),
            self.answer(assignment="missing"),
        ):
            with self.subTest(message=message):
                self.assertEqual(self.hand_back(message)["permissionDecision"], "deny")
        self.assertEqual(list((self.run_folder / "findings").iterdir()), [])

    def test_the_last_message_is_corrected_only_once(self):
        self.assertEqual(self.stop('{"run": ')["decision"], "block")
        self.assertIsNone(self.stop('{"run": ', again=True))
        self.assertIsNone(self.stop("Done."))
        self.assertIsNone(self.stop(self.answer()))
        self.assertTrue((self.run_folder / "findings" / "code.json").is_file())


if __name__ == "__main__":
    unittest.main()
