import unittest

from tests.support import FolderTest
from veteran_audit import inventory, plan
from veteran_audit.adapters import ADAPTERS
from veteran_audit.groups import GROUPS


class PlanTest(FolderTest):
    def setUp(self):
        super().setUp()
        self.run_folder = self.root.parent / "run"
        (self.run_folder / "assignments").mkdir(parents=True)
        self.git("init", "--quiet")

    def plan(self, **options):
        description = inventory.inspect(self.root)
        return plan.make_plan(self.run_folder, description, plan.PlanOptions(**options))["assignments"]

    def text_of(self, assignment):
        return (self.run_folder / "assignments" / f"{assignment}.md").read_text(encoding="utf-8")

    def test_the_quick_auditor_also_sees_tests(self):
        self.write("src/app.py", "x\n")
        self.write("tests/test_app.py", "x\n")
        self.plan(depth="quick")
        self.assertIn("tests/test_app.py", self.text_of("general"))
        self.plan(depth="quick", only=["security"])
        self.assertNotIn("tests/test_app.py", self.text_of("general"))

    def test_each_group_reads_what_matters_to_it_first(self):
        self.write("src/quiet.py", "x\n" * 10)
        self.write("src/busy.py", "x\n" * 10)
        self.write("src/login.py", "x\n")
        self.write("tests/test_login.py", "x\n" * 90)
        self.commit_all()
        self.write("src/busy.py", "y\n" * 10)
        self.commit_all()
        description = inventory.inspect(self.root)
        order = {group: [item["path"] for item in plan.files_for(group, description, set())] for group in GROUPS}
        self.assertEqual(order["security"], ["src/login.py", "src/busy.py", "src/quiet.py"])
        self.assertEqual(order["code"], ["src/busy.py", "src/quiet.py", "src/login.py"])
        self.assertEqual(order["confidence"], ["tests/test_login.py"])

    def test_a_file_with_a_secret_goes_to_no_auditor(self):
        self.write("src/app.py", "x\n")
        self.write("src/leak.py", "x\n")
        for assignment in self.plan(excluded={"src/leak.py"}):
            self.assertNotIn("leak.py", self.text_of(assignment["name"]))

    def test_the_partner_replaces_our_security_auditor(self):
        self.write("src/app.py", "x\n")
        self.write("README.md", "x")
        names = [assignment["name"] for assignment in self.plan(partner_does_security=True)]
        self.assertEqual(names, ["architecture", "code", "robustness", "confidence"])

    def test_quick_uses_one_auditor_for_every_pillar(self):
        self.write("src/app.py", "x\n")
        self.assertEqual([assignment["name"] for assignment in self.plan(depth="quick")], ["general"])
        self.assertIn("`solid`", self.text_of("general"))
        self.assertIn("`security`", self.text_of("general"))

    def test_only_the_requested_subject(self):
        self.write("src/app.py", "x\n")
        self.assertEqual([assignment["name"] for assignment in self.plan(only=["code"])], ["code"])

    def test_batches_respect_the_limits(self):
        files = [{"path": str(number), "lines": 10} for number in range(10)]
        limits = {"files": 3, "lines": 25, "batches": 2}
        self.assertEqual([len(batch) for batch in plan.split_batches(files, limits)], [2, 2])
        self.assertEqual(plan.split_batches([], limits), [])

    def test_a_small_context_gets_shorter_assignments_with_the_same_code(self):
        for number in range(6):
            self.write(f"src/file{number}.py", "x\n" * 600)
        self.assertEqual(len(self.plan(only=["code"])), 1)
        # One file per assignment, up to the same 4000 lines in total.
        self.assertEqual(len(self.plan(only=["code"], small=True)), 4)

    def test_only_claude_code_receives_names_of_models(self):
        self.write("src/app.py", "x\n")
        self.assertEqual(self.plan(only=["code"], adapter=ADAPTERS["claude-code"])[0]["model"], "sonnet")
        self.assertNotIn("model", self.plan(only=["code"])[0])

    def test_older_languages_get_their_own_advice(self):
        self.write("src/app.py", "x\n")
        self.plan(only=["code"])
        self.assertNotIn("copybook", self.text_of("code"))
        self.write("PAYROLL.CBL", "x\n")
        self.plan(only=["code"])
        self.assertIn("copybook", self.text_of("code"))

    def test_every_pillar_is_explained_in_its_checklist(self):
        for name, group in GROUPS.items():
            checklist = (plan.CHECKLISTS / f"{name}.md").read_text(encoding="utf-8")
            for pillar in group["pillars"]:
                self.assertIn(f"`{pillar}`", checklist)


if __name__ == "__main__":
    unittest.main()
