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

    def test_refuses_a_link_to_an_audit(self):
        link = self.temporary / (workspace.PREFIX + "link")
        self.link(link, workspace.create())
        self.assert_refused("not_an_audit", workspace.find, link)

    def test_a_skipped_step_is_explained(self):
        self.assert_refused("step_missing", workspace.read_json, workspace.create() / "plan.json")


if __name__ == "__main__":
    unittest.main()
