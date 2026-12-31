import os
import tempfile
import unittest
from unittest import mock

from tests.support import FolderTest
from veteran_audit import workspace


class WorkspaceTest(FolderTest):
    """The system's temporary folder is replaced by one that belongs to the test."""

    def setUp(self):
        super().setUp()
        self.temporary = self.root.parent
        patch = mock.patch.object(tempfile, "tempdir", str(self.temporary))
        patch.start()
        self.addCleanup(patch.stop)

    def test_deletes_its_own_folder_even_with_read_only_files(self):
        run = workspace.create()
        (run / "object").write_text("x")
        (run / "object").chmod(0o400)
        workspace.close(run)
        self.assertFalse(run.exists())

    def test_refuses_any_other_folder(self):
        unmarked = self.temporary / (workspace.PREFIX + "unmarked")
        elsewhere = self.root / (workspace.PREFIX + "elsewhere")
        for folder in (unmarked, elsewhere):
            folder.mkdir()
        (elsewhere / workspace.MARKER).touch()
        (self.root / workspace.MARKER).touch()
        run = workspace.create()
        # Deleting is switched off here, so a mistake in the check could not delete anything.
        with mock.patch.object(workspace, "remove_tree") as remove_tree:
            for folder in (self.root, self.temporary, unmarked, elsewhere, run / ".." / self.root.name):
                with self.subTest(folder=folder):
                    self.assert_refused("not_an_audit", workspace.close, folder)
        remove_tree.assert_not_called()

    @unittest.skipUnless(hasattr(os, "getuid"), "Windows has no owner to compare")
    def test_refuses_a_folder_that_another_user_could_have_made(self):
        run = workspace.create()
        with mock.patch.object(workspace.os, "getuid", return_value=os.getuid() + 1):
            self.assert_refused("not_an_audit", workspace.find, run)
        run.chmod(0o777)
        self.assert_refused("not_an_audit", workspace.find, run)

    def test_refuses_a_false_audit_inside_a_project(self):
        false = self.root / (workspace.PREFIX + "false")
        false.mkdir(mode=0o700)
        (false / workspace.MARKER).touch()
        self.assert_refused("not_an_audit", workspace.find, false)

    def test_refuses_a_link_to_an_audit(self):
        link = self.temporary / (workspace.PREFIX + "link")
        self.link(link, workspace.create())
        self.assert_refused("not_an_audit", workspace.find, link)

    def test_a_skipped_step_is_explained(self):
        self.assert_refused("step_missing", workspace.read_json, workspace.create() / "plan.json")


if __name__ == "__main__":
    unittest.main()
